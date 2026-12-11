"""Locust workload for the authenticated Hall data requests."""

import itertools
import json
import os
import threading
from pathlib import Path

from locust import HttpUser, between, events, task
from locust.exception import StopUser


BASE_URL = os.environ.get("LOADTEST_BASE_URL", "https://localhost:5000").rstrip("/")
USERS_FILE = Path(
    os.environ.get("LOADTEST_USERS_FILE", Path(__file__).with_name("loadtest_users.json"))
).expanduser()
CA_BUNDLE = Path(
    os.environ.get(
        "LOADTEST_CA_BUNDLE",
        Path(__file__).with_name("secrets") / "ca-bundle.pem",
    )
).expanduser()


def load_accounts(path):
    """Load the account pool and fail early if credentials or the trusted CA are missing."""
    if not CA_BUNDLE.is_file():
        raise RuntimeError(
            f"Local CA bundle not found: {CA_BUNDLE}. "
            "Generate the project certificates or set LOADTEST_CA_BUNDLE."
        )
    try:
        with path.open(encoding="utf-8") as users_file:
            data = json.load(users_file)
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Could not read Locust accounts from {path}: {exc}") from exc

    accounts = data.get("users") if isinstance(data, dict) else None
    if not isinstance(accounts, list) or not accounts:
        raise RuntimeError(f"No load-test accounts found in {path}")
    required = ("email", "password", "playerId")
    if any(
        not isinstance(account, dict)
        or any(not isinstance(account.get(field), str) or not account[field] for field in required)
        for account in accounts
    ):
        raise RuntimeError(f"Invalid account entry in {path}")
    return accounts


ACCOUNTS = load_accounts(USERS_FILE)
_account_index = itertools.count()
_account_lock = threading.Lock()


def acquire_account():
    """Assign one account per virtual user without concurrent duplicate allocation."""
    with _account_lock:
        index = next(_account_index)
        if index >= len(ACCOUNTS):
            raise StopUser(
                f"Only {len(ACCOUNTS)} test accounts are available; "
                "create a larger pool before increasing Locust users."
            )
        return ACCOUNTS[index]


def is_profile(payload, player_id=None):
    """Check the profile envelope returned by login and GET /players/{playerId}."""
    player = payload.get("player") if isinstance(payload, dict) else None
    if not isinstance(player, dict):
        return False, "response is missing the player object"
    required = ("playerId", "email", "nickname", "avatar", "bio", "createdAt")
    if any(field not in player for field in required):
        return False, "player profile is missing required fields"
    if not all(isinstance(player[field], str) for field in required):
        return False, "player profile contains invalid field types"
    if any(not player[field] for field in ("playerId", "email", "nickname", "avatar", "createdAt")):
        return False, "player profile contains an empty required value"
    if player_id is not None and player["playerId"] != player_id:
        return False, "returned playerId does not match the logged-in account"
    return True, ""


def is_collection(payload):
    """Validate the three starter cards, their active team, and progress counts."""
    if not isinstance(payload, dict) or not isinstance(payload.get("monsters"), list):
        return False, "response is missing the monsters array"
    if len(payload["monsters"]) != 3:
        return False, "a newly registered player must have three starter cards"
    if not isinstance(payload.get("team"), list) or len(payload["team"]) != 3:
        return False, "collection must contain a three-card team"
    if any(not isinstance(monster_id, str) or not monster_id for monster_id in payload["team"]):
        return False, "collection contains an invalid team card ID"
    if len(set(payload["team"])) != 3:
        return False, "collection team card IDs must be distinct"
    progress = payload.get("progress")
    if not isinstance(progress, dict):
        return False, "response is missing progress"
    if (
        not isinstance(progress.get("owned"), int)
        or isinstance(progress.get("owned"), bool)
        or not isinstance(progress.get("total"), int)
        or isinstance(progress.get("total"), bool)
        or progress["owned"] < 0
        or progress["total"] < 1
    ):
        return False, "collection progress values are invalid"
    monster_ids = [
        monster.get("id") if isinstance(monster, dict) else None
        for monster in payload["monsters"]
    ]
    if any(not isinstance(monster_id, str) or not monster_id for monster_id in monster_ids):
        return False, "collection contains an invalid monster"
    if len(set(monster_ids)) != 3 or set(payload["team"]) != set(monster_ids):
        return False, "the team must match the three owned starter cards"
    if progress["owned"] != 3 or progress["total"] < progress["owned"]:
        return False, "collection progress does not match the starter cards"
    return True, ""


def is_catalog(payload):
    """Check that the catalog contains uniquely identified cards and ownership flags."""
    monsters = payload.get("monsters") if isinstance(payload, dict) else None
    if not isinstance(monsters, list) or not monsters:
        return False, "response is missing the catalog monsters"
    if any(
        not isinstance(monster, dict)
        or not isinstance(monster.get("id"), str)
        or not monster["id"]
        or not isinstance(monster.get("owned"), bool)
        for monster in monsters
    ):
        return False, "catalog contains an invalid monster"
    monster_ids = [monster["id"] for monster in monsters]
    if len(set(monster_ids)) != len(monster_ids):
        return False, "catalog contains duplicate monster IDs"
    return True, ""


def is_history(payload):
    """Validate encounter records and the requested 100-item pagination envelope."""
    if not isinstance(payload, dict) or not isinstance(payload.get("encounters"), list):
        return False, "response is missing the encounters array"
    pagination = payload.get("pagination")
    if not isinstance(pagination, dict):
        return False, "response is missing pagination"
    if (
        pagination.get("limit") != 100
        or pagination.get("offset") != 0
        or not isinstance(pagination.get("total"), int)
        or isinstance(pagination.get("total"), bool)
        or pagination["total"] < 0
    ):
        return False, "encounter pagination values are invalid"
    if pagination["total"] < len(payload["encounters"]):
        return False, "encounter total is smaller than the returned page"
    for encounter in payload["encounters"]:
        if (
            not isinstance(encounter, dict)
            or not isinstance(encounter.get("battleId"), str)
            or not encounter["battleId"]
            or not isinstance(encounter.get("boss"), dict)
            or not isinstance(encounter["boss"].get("id"), str)
            or not isinstance(encounter.get("teamUsed"), list)
            or len(encounter["teamUsed"]) != 3
            or any(
                not isinstance(card, dict) or not isinstance(card.get("id"), str)
                for card in encounter["teamUsed"]
            )
            or encounter.get("result") not in ("win", "loss")
            or not isinstance(encounter.get("outcome"), str)
            or not isinstance(encounter.get("turns"), int)
            or isinstance(encounter.get("turns"), bool)
            or encounter["turns"] < 0
            or not isinstance(encounter.get("startedAt"), str)
            or not isinstance(encounter.get("completedAt"), str)
        ):
            return False, "encounter history contains an invalid record"
    return True, ""


def is_tutorial(payload):
    """Check the title, objective, and non-empty rules returned by GET /tutorial."""
    if not isinstance(payload, dict):
        return False, "tutorial response must be a JSON object"
    if (
        not isinstance(payload.get("title"), str)
        or not payload["title"]
        or not isinstance(payload.get("objective"), str)
        or not payload["objective"]
        or not isinstance(payload.get("rules"), list)
        or not payload["rules"]
        or any(not isinstance(rule, str) or not rule for rule in payload["rules"])
    ):
        return False, "tutorial is missing its title, objective, or rules"
    return True, ""


# The Hall fetches all five resources; equal task weights keep the repeated workload balanced.
class HallUser(HttpUser):
    host = BASE_URL
    wait_time = between(1, 3)

    def on_start(self):
        self.client.verify = str(CA_BUNDLE)
        self.account = acquire_account()
        self.player_id = self.account["playerId"]
        login_ok = False
        self.access_token = None

        with self.client.post(
            "/auth/login",
            json={
                "email": self.account["email"],
                "password": self.account["password"],
            },
            name="POST /auth/login",
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"expected HTTP 200, received {response.status_code}")
            else:
                try:
                    payload = response.json()
                except ValueError:
                    response.failure("login response is empty or invalid JSON")
                else:
                    valid, message = is_profile(payload, self.player_id)
                    if valid and payload["player"]["email"] == self.account["email"]:
                        access_token = payload.get("access_token")
                        if not isinstance(access_token, str) or not access_token:
                            response.failure("login response is missing a valid access_token")
                        else:
                            self.access_token = access_token
                            response.success()
                            login_ok = True
                    else:
                        response.failure(message or "login returned the wrong account")
        if not login_ok:
            raise StopUser("Login failed; this virtual user will not call Hall endpoints")
        self.client.headers.update({"Authorization": f"Bearer {self.access_token}"})

    def request_json(self, path, metric_name, validator, params=None):
        """Record unexpected status codes and invalid JSON/payloads as Locust failures."""
        with self.client.get(
            path,
            params=params,
            name=metric_name,
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"expected HTTP 200, received {response.status_code}")
                return
            try:
                payload = response.json()
            except ValueError:
                response.failure("response is empty or invalid JSON")
                return
            valid, message = validator(payload)
            if valid:
                response.success()
            else:
                response.failure(message)

    @task(1)
    def hall_profile(self):
        self.request_json(
            f"/players/{self.player_id}",
            "GET /players/{playerId}",
            lambda payload: is_profile(payload, self.player_id),
        )

    @task(1)
    def hall_collection(self):
        self.request_json(
            f"/players/{self.player_id}/collection",
            "GET /players/{playerId}/collection",
            is_collection,
        )

    @task(1)
    def hall_catalog(self):
        self.request_json(
            "/monsters",
            "GET /monsters",
            is_catalog,
            params={"playerId": self.player_id},
        )

    @task(1)
    def hall_encounters(self):
        self.request_json(
            f"/players/{self.player_id}/encounters",
            "GET /players/{playerId}/encounters",
            is_history,
            params={"limit": 100},
        )

    @task(1)
    def hall_tutorial(self):
        self.request_json("/tutorial", "GET /tutorial", is_tutorial)


@events.test_start.add_listener
def validate_user_count(environment):
    # Do not silently run fewer users than requested when the account pool is too small.
    runner = environment.runner
    target_user_count = getattr(runner, "target_user_count", None)
    if target_user_count is not None and target_user_count > len(ACCOUNTS):
        raise RuntimeError(
            f"Locust was configured for {target_user_count} users, but only "
            f"{len(ACCOUNTS)} accounts are available."
        )
