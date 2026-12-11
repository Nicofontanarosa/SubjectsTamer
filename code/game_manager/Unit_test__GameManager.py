#!non usare questo file per testare il servizio, ma solo per testare le funzioni interne del modulo game_manager.py
#!non aggiungerlo al dockerfile, non è necessario per il servizio in produzione.
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pytest


# Usa il catalogo locale quando il modulo carica il servizio durante i test.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
with patch.dict(
    os.environ,
    {"CATALOG_PATH": str(PROJECT_ROOT / "shared" / "catalog.json")},
):
    from game_manager import app as game_manager


#1
@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ({"playerId": "p1"}, "p1"),
        (None, None),
        ([], None),
        ({}, None),
        ({"playerId": ""}, None),
        ({"playerId": 123}, None),
    ],
)
def test__player_id_from_request__accepts_only_non_empty_strings(body, expected):
    # Il playerId è valido solo se il corpo è un dizionario con una stringa non vuota.
    assert game_manager.player_id_from_request(body) == expected


def test__delete_completed_battles__removes_only_target_player(tmp_path):
    database_path = tmp_path / "game_manager.sqlite"
    connection = sqlite3.connect(database_path)
    connection.execute(
        "CREATE TABLE completed_battles "
        "(battle_id TEXT PRIMARY KEY, player_id TEXT NOT NULL)"
    )
    connection.executemany(
        "INSERT INTO completed_battles (battle_id, player_id) VALUES (?, ?)",
        [
            ("battle-p1", "p1"),
            ("battle-p1-other", "p1"),
            ("battle-p2", "p2"),
        ],
    )
    connection.commit()
    connection.close()

    with patch.object(
        game_manager,
        "connect",
        side_effect=lambda _: sqlite3.connect(database_path),
    ):
        game_manager.delete_completed_battles("p1")

    with sqlite3.connect(database_path) as connection:
        remaining = connection.execute(
            "SELECT battle_id, player_id FROM completed_battles ORDER BY battle_id"
        ).fetchall()

    assert remaining == [("battle-p2", "p2")]


#2
def test_alive_monster_in_team_excludes_knocked_out_members():
    battle = {
        "team": [            
            {"id": "alive", "currentHp": 1},
            {"id": "knocked-out", "currentHp": 0},
        ]
    }

    # I membri con zero HP non devono essere selezionati come vivi.
    assert game_manager.alive_monster_in_team(battle) == [
        {"id": "alive", "currentHp": 1}
    ]


#3 testo se calcola bene i moltiplicatori di vantaggio/svantaggio tra dipartimenti.
@pytest.mark.parametrize(
    ("attacker_department", "defender_department", "expected"),
    [
        ("Computer Science", "Engineering", (1.2, 0.8)),
        ("Engineering", "Computer Science", (1.0, 1.0)),
        ("Engineering", "Medicina e Chirurgia", (1.2, 0.8)),
        ("Medicina e Chirurgia", "Giurisprudenza", (1.2, 0.8)),
        ("Giurisprudenza", "Computer Science", (1.2, 0.8)),
    ],
)
def test_type_matchup_returns_expected_multipliers(
    attacker_department, defender_department, expected
):
    assert (
        game_manager.type_matchup_calculation(
            attacker_department, defender_department
        )
        == expected
    )


#4
def test_strike_applies_advantage_and_minimum_damage():
    attacker = {
        "department": "Computer Science",
        "stats": {"attack": 10},
    }
    defender = {
        "department": "Engineering",
        "stats": {"defense": 10},
    }

    # Sostituisce la componente casuale per rendere prevedibile il danno.
    with patch.object(game_manager.random, "uniform", return_value=1.8):
        assert game_manager.strike(attacker, defender, is_boss=False) == (
            19,
            True,
            True,
        )

    #caso con danno minimo
    attacker["stats"]["attack"] = 1
    defender["department"] = "Computer Science"
    defender["stats"]["defense"] = 100
    with patch.object(game_manager.random, "uniform", return_value=1.65):
        assert game_manager.strike(attacker, defender, is_boss=False) == (
            6,
            False,
            False,
        )


#5
def test_append_event__keeps_only_the_latest_24_events():
    battle = {
        "turns": 25,
        "events": [{"turn": turn, "text": str(turn)} for turn in range(24)],
        "latestEvent": "23",
    }

    game_manager.append_event(battle, "latest")

    # L'evento più vecchio viene eliminato e latestEvent riflette l'ultimo testo.
    assert len(battle["events"]) == 24
    assert battle["events"][0] == {"turn": 1, "text": "1"}
    assert battle["events"][-1] == {"turn": 25, "text": "latest"}
    assert battle["latestEvent"] == "latest"



#6
def test_make_boss_boosts_stats_without_mutating_the_monster():
    monster = {
        "id": "m1",
        "stats": {"hp": 11, "attack": 2, "defense": 3},
    }

    boss = game_manager.make_boss(monster)

    # Il boss riceve statistiche potenziate mentre il mostro sorgente resta invariato.
    assert boss["normalStats"] == {"hp": 11, "attack": 2, "defense": 3}
    assert boss["battleStats"] == {"hp": 28, "attack": 5, "defense": 8}
    assert boss["stats"] == boss["battleStats"]
    assert boss["currentHp"] == 28
    assert boss["isBoss"] is True
    assert monster["stats"] == {"hp": 11, "attack": 2, "defense": 3}


#7
def test_public_battle_exposes_battle_fields_only():
    battle = {
        "battleId": "b1",
        "playerId": "p1",
        "boss": {},
        "team": [],
        "initiative": "player",
        "activeTurn": "player",
        "turns": 0,
        "status": "in_progress",
        "result": None,
        "outcome": None,
        "reward": None,
        "events": [],
        "latestEvent": "",
        "startedAt": "start",
        "completedAt": None,
        "finalized": False,
        "lastActivityTime": "internal",
    }

    public = game_manager.public_battle(battle)

    # I dati interni di gestione non devono essere inclusi nella risposta pubblica.
    assert "lastActivityTime" not in public
    assert public["battleId"] == "b1"
    assert len(public) == len(battle) - 1


#8
def test_boss_turn_damages_a_living_ally_and_records_the_turn():
    battle = {
        "boss": {
            "name": "Boss",
            "department": "Computer Science",
            "battleStats": {"attack": 20},
        },
        "team": [
            {
                "name": "Ally",
                "department": "Computer Science",
                "stats": {"defense": 10},
                "currentHp": 20,
            }
        ],
        "turns": 0,
        "events": [],
    }

    
    with patch.object( #(sostituisce la scelta casuale del bersaglio con il primo alleato vivo per rendere il test prevedibile)
        game_manager.random, "choice", side_effect=lambda targets: targets[0]
    ):
        with patch.object(game_manager.random, "uniform", return_value=0.5):
            game_manager.boss_turn(battle)

    assert battle["team"][0]["currentHp"] == 12
    assert battle["turns"] == 1
    assert battle["events"][-1]["turn"] == 1
    assert "struck Ally for 8 damage" in battle["latestEvent"]


#9 questo test verifica che la funzione cleanup_expired rimuova correttamente le battaglie scadute e gli indici dei giocatori.
def test_cleanup_expired_removes_stale_battle_and_player_index():
    expired_at = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    active_at = datetime.now(timezone.utc).isoformat()
    battles = {
        "expired": {"playerId": "p1", "lastActivityTime": expired_at},
        "active": {"playerId": "p2", "lastActivityTime": active_at},
    }
    player_battles = {"p1": "expired", "p2": "active"}

    # Ripristina gli archivi globali dopo il test per non interferire con altri test.
    with patch.dict(game_manager.BATTLES, battles, clear=True):
        with patch.dict(game_manager.PLAYER_BATTLES, player_battles, clear=True):
            game_manager.cleanup_expired()

            assert "expired" not in game_manager.BATTLES
            assert "active" in game_manager.BATTLES
            assert "p1" not in game_manager.PLAYER_BATTLES
            assert game_manager.PLAYER_BATTLES["p2"] == "active"


def test_downstream_5xx_waits_for_the_next_reconciliation_cycle():
    response_503 = type("Response", (), {"status_code": 503, "text": "temporary"})()

    with patch.object(game_manager.requests, "post", return_value=response_503) as post_request:
        result = game_manager.call_downstream_once(
            battle_id="battle-1",
            player_id="player-1",
            service="encounter",
            endpoint="https://encounter/internal/encounters",
            payload={"battleId": "battle-1"},
        )

    assert result["status"] == "pending"
    assert result["diagnostic"]["nextRetrySeconds"] == game_manager.RECONCILIATION_INTERVAL_SECONDS
    post_request.assert_called_once()


def test_downstream_retry_does_not_retry_deterministic_client_errors():
    response_400 = type("Response", (), {"status_code": 400, "text": "invalid payload"})()

    with patch.object(game_manager.requests, "post", return_value=response_400) as post_request:
        result = game_manager.call_downstream_once(
            battle_id="battle-2",
            player_id="player-2",
            service="collector",
            endpoint="https://collector/internal/players/player-2/collection/monsters",
            payload={"monsterId": "invalid"},
        )

    assert result["status"] == "failed_4xx"
    assert result["diagnostic"]["status_code"] == 400
    post_request.assert_called_once()


def test_pending_scan_continues_after_one_battle_remains_transient():
    with patch.object(
        game_manager, "get_pending_battles", return_value=["battle-pending", "battle-ready"]
    ), patch.object(
        game_manager, "reconcile_battle", side_effect=["pending", "succeeded"]
    ) as reconcile:
        game_manager.reconcile_pending_battles_once()

    assert reconcile.call_count == 2
    assert [call.args[0] for call in reconcile.call_args_list] == [
        "battle-pending",
        "battle-ready",
    ]


def test_pending_scan_continues_after_unexpected_record_error():
    with patch.object(
        game_manager, "get_pending_battles", return_value=["battle-broken", "battle-ready"]
    ), patch.object(
        game_manager,
        "reconcile_battle",
        side_effect=[RuntimeError("unexpected record error"), "succeeded"],
    ) as reconcile:
        game_manager.reconcile_pending_battles_once()

    assert reconcile.call_count == 2
    assert [call.args[0] for call in reconcile.call_args_list] == [
        "battle-broken",
        "battle-ready",
    ]


def test_permanent_downstream_error_deletes_the_successful_side_effect(tmp_path, monkeypatch):
    def connect_test_database(database_name):
        connection = sqlite3.connect(tmp_path / database_name)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        return connection

    monkeypatch.setattr(game_manager, "connect", connect_test_database)
    game_manager.initialize_database()
    game_manager.save_completed_battle(
        {
            "battle_id": "battle-compensation",
            "player_id": "player-compensation",
            "boss_id": "boss-compensation",
            "team_json": '["one","two","three"]',
            "result": "win",
            "outcome": "victory",
            "turns": 3,
            "started_at": "2026-12-02T00:00:00+00:00",
            "completed_at": "2026-12-02T00:01:00+00:00",
            "collector_status": "pending",
            "encounter_status": "pending",
            "updated_at": "2026-12-02T00:01:00+00:00",
        }
    )
    game_manager.update_propagation_status("battle-compensation", "collector", "succeeded")
    game_manager.update_propagation_status(
        "battle-compensation",
        "encounter",
        "failed_4xx",
        {"status_code": 400, "response": "invalid encounter"},
    )
    response_204 = type("Response", (), {"status_code": 204, "text": ""})()

    with patch.object(game_manager.requests, "delete", return_value=response_204) as delete_request:
        result = game_manager.mark_completed_record_terminal("battle-compensation")

    row = game_manager.get_completed_battle("battle-compensation")
    assert result == "cancelled"
    assert row["finalized"] == 1
    assert row["compensation_status"] == "compensated"
    assert row["collector_compensation_status"] == "succeeded"
    assert delete_request.call_args.args[0].endswith(
        "/internal/players/player-compensation/collection/monsters/boss-compensation"
    )