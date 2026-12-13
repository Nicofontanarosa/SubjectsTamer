"""Authenticated Locust workload: one login and one complete battle per account."""

import itertools
import json
import logging
import os
import threading
from pathlib import Path

import gevent
from locust import HttpUser, between, events, task
from locust.exception import StopUser


BASE_URL = os.environ.get("LOADTEST_BASE_URL", "https://localhost:5001").rstrip("/")
USERS_FILE = Path(
    os.environ.get(
        "LOADTEST_USERS_FILE",
        Path(__file__).with_name(".loadtest_users.json"),
    )
).expanduser()
CA_BUNDLE = Path(
    os.environ.get(
        "LOADTEST_CA_BUNDLE",
        Path(__file__).with_name("secrets") / "ca-bundle.pem",
    )
).expanduser()
EXPECTED_USERS = 300
MAX_BATTLE_ACTIONS = 100
REQUEST_TIMEOUT = 45
LOGGER = logging.getLogger("locust.battle")


def load_accounts():
    if not CA_BUNDLE.is_file():
        raise RuntimeError(f"Gateway CA bundle not found: {CA_BUNDLE}")
    try:
        with USERS_FILE.open(encoding="utf-8") as source:
            data = json.load(source)
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Could not read account pool {USERS_FILE}: {exc}") from exc
    accounts = data.get("users") if isinstance(data, dict) else None
    if not isinstance(accounts, list) or len(accounts) != EXPECTED_USERS:
        raise RuntimeError(
            f"Expected exactly {EXPECTED_USERS} accounts in {USERS_FILE}"
        )
    required = ("email", "password", "playerId")
    for index, account in enumerate(accounts, start=1):
        if (
            not isinstance(account, dict)
            or any(
                not isinstance(account.get(field), str) or not account[field]
                for field in required
            )
            or account["email"] != f"locust-loadtest-{index:04d}@example.test"
        ):
            raise RuntimeError(f"Invalid load-test account at index {index}")
    return accounts


ACCOUNTS = load_accounts()
_account_index = itertools.count()
_account_lock = threading.Lock()
_completed_battles = 0
_completed_lock = threading.Lock()


def acquire_account():
    with _account_lock:
        index = next(_account_index)
    if index >= len(ACCOUNTS):
        raise StopUser("No unique test account is available for this virtual user")
    return ACCOUNTS[index]


def parse_json(response, expected_statuses, metric_name):
    if response.status_code not in expected_statuses:
        response.failure(
            f"expected HTTP {expected_statuses}, received {response.status_code}"
        )
        return None
    try:
        payload = response.json()
    except ValueError:
        response.failure("response is empty or invalid JSON")
        return None
    return payload


def valid_battle(payload, player_id):
    return (
        isinstance(payload, dict)
        and isinstance(payload.get("battleId"), str)
        and bool(payload["battleId"])
        and payload.get("playerId") == player_id
        and payload.get("status") in ("in_progress", "won", "lost")
        and isinstance(payload.get("team"), list)
    )


class BattleUser(HttpUser):
    host = BASE_URL
    wait_time = between(0.1, 0.4)

    def on_start(self):
        self.client.verify = str(CA_BUNDLE)
        self.account = acquire_account()
        self.player_id = self.account["playerId"]
        self.access_token = None

        with self.client.post(
            "/auth/login",
            json={
                "email": self.account["email"],
                "password": self.account["password"],
            },
            name="POST /auth/login",
            timeout=REQUEST_TIMEOUT,
            catch_response=True,
        ) as response:
            payload = parse_json(response, (200,), "POST /auth/login")
            if payload is None:
                pass
            else:
                player = payload.get("player")
                token = payload.get("access_token")
                if (
                    not isinstance(player, dict)
                    or player.get("playerId") != self.player_id
                    or player.get("email") != self.account["email"]
                    or not isinstance(token, str)
                    or not token
                ):
                    response.failure("login returned the wrong profile or no access token")
                else:
                    self.access_token = token
                    response.success()

        if not self.access_token:
            raise StopUser("Login failed; no battle requests will be sent")
        self.client.headers.update(
            {"Authorization": f"Bearer {self.access_token}"}
        )

    def post_battle_json(self, path, body, metric_name, expected_statuses):
        with self.client.post(
            path,
            json=body,
            name=metric_name,
            timeout=REQUEST_TIMEOUT,
            catch_response=True,
        ) as response:
            payload = parse_json(response, expected_statuses, metric_name)
            if payload is None:
                return None
            if not valid_battle(payload, self.player_id):
                response.failure("battle response is missing valid player or state fields")
                return None
            response.success()
            return payload

    def verify_history(self, battle_id, expected_result):
        with self.client.get(
            f"/players/{self.player_id}/encounters",
            params={"limit": 100},
            name="GET /players/{playerId}/encounters (battle verification)",
            timeout=REQUEST_TIMEOUT,
            catch_response=True,
        ) as response:
            payload = parse_json(response, (200,), "encounter history")
            if payload is None:
                return False
            encounters = payload.get("encounters") if isinstance(payload, dict) else None
            if not isinstance(encounters, list):
                response.failure("encounter history is missing its encounters array")
                return False
            match = next(
                (
                    encounter
                    for encounter in encounters
                    if isinstance(encounter, dict)
                    and encounter.get("battleId") == battle_id
                ),
                None,
            )
            if (
                not isinstance(match, dict)
                or match.get("result") not in ("win", "loss")
                or match["result"] != expected_result
            ):
                response.failure(
                    "completed battle result is missing or differs from encounter history"
                )
                return False
            response.success()
            return True

    @task
    def complete_one_battle(self):
        battle = self.post_battle_json(
            "/battles",
            {"playerId": self.player_id},
            "POST /battles",
            (200, 201),
        )
        if battle is None:
            raise StopUser("Could not start a valid battle")

        for _ in range(MAX_BATTLE_ACTIONS):
            if battle["status"] in ("won", "lost"):
                break
            living_team = [
                member
                for member in battle["team"]
                if isinstance(member, dict)
                and isinstance(member.get("id"), str)
                and isinstance(member.get("currentHp"), int)
                and not isinstance(member.get("currentHp"), bool)
                and member["currentHp"] > 0
            ]
            if battle["status"] != "in_progress" or not living_team:
                LOGGER.error("Battle state cannot continue for player %s", self.player_id)
                raise StopUser("Battle response has no valid living attacker")

            battle = self.post_battle_json(
                f"/battles/{battle['battleId']}/actions",
                {
                    "playerId": self.player_id,
                    "actionType": "attack",
                    "moveId": living_team[0]["id"],
                },
                "POST /battles/{battleId}/actions",
                (200,),
            )
            if battle is None:
                raise StopUser("Battle action failed; POST actions are not retried")
        else:
            LOGGER.error(
                "Battle exceeded %d actions for player %s",
                MAX_BATTLE_ACTIONS,
                self.player_id,
            )
            raise StopUser("Battle did not reach a terminal state")

        if battle["status"] not in ("won", "lost"):
            raise StopUser("Battle response did not contain a terminal status")
        if battle.get("result") not in ("win", "loss"):
            raise StopUser("Battle response did not contain a valid result")
        if not self.verify_history(battle["battleId"], battle["result"]):
            raise StopUser("Completed battle was not persisted in encounter history")

        global _completed_battles
        with _completed_lock:
            _completed_battles += 1
            completed = _completed_battles
        LOGGER.info(
            "Verified terminal battle %d/%d for player %s (%s)",
            completed,
            len(ACCOUNTS),
            self.player_id,
            battle.get("result"),
        )
        if completed == len(ACCOUNTS):
            gevent.spawn_later(0.1, self.environment.runner.quit)
        raise StopUser()


@events.test_start.add_listener
def validate_requested_user_count(environment):
    runner = environment.runner
    target_user_count = getattr(runner, "target_user_count", None)
    if target_user_count is not None and target_user_count > len(ACCOUNTS):
        raise RuntimeError(
            f"Requested {target_user_count} users but only {len(ACCOUNTS)} accounts exist"
        )


@events.test_stop.add_listener
def report_completed_battles(environment, **_kwargs):
    LOGGER.info("Terminal battles verified: %d/%d", _completed_battles, len(ACCOUNTS))
    if _completed_battles != len(ACCOUNTS):
        environment.process_exit_code = 1
