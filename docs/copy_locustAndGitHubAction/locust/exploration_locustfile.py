"""Authenticated, read-only Locust workload for the non-battle player experience."""

# Provides a thread-safe sequence of account indexes for virtual users.
import itertools
import json
import os
import threading
import time
from pathlib import Path
from urllib.parse import quote

from locust import HttpUser, between, events, task
from locust.exception import StopUser
from locust.runners import LocalRunner

# Read the target API URL and supporting file paths from environment variables.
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
        Path(__file__).resolve().parents[2] / "secrets" / "ca-bundle.pem",
    )
).expanduser()

# Load-test configuration: account pool size, request timeout, and token refresh buffer.
EXPECTED_USERS = 150
REQUEST_TIMEOUT = 45
TOKEN_REFRESH_MARGIN = 60

# Load and validate the dedicated test accounts before Locust starts spawning users.
def load_accounts():
    # Require the trusted CA certificate bundle used to verify the HTTPS gateway.
    if not CA_BUNDLE.is_file():
        raise RuntimeError(f"Gateway CA bundle not found: {CA_BUNDLE}")
    try:
        with USERS_FILE.open(encoding="utf-8") as source:
            data = json.load(source)
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Could not read account pool {USERS_FILE}: {exc}") from exc

    # The account file must contain exactly the expected number of user records.
    accounts = data.get("users") if isinstance(data, dict) else None
    if not isinstance(accounts, list) or len(accounts) != EXPECTED_USERS:
        raise RuntimeError(
            f"Expected exactly {EXPECTED_USERS} accounts in {USERS_FILE}"
        )
    # Validate each record and enforce the expected deterministic test-email pattern.
    for index, account in enumerate(accounts, start=1):
        if (
            not isinstance(account, dict)
            or any(
                not isinstance(account.get(field), str) or not account[field]
                for field in ("email", "password", "playerId")
            )
            or account["email"] != f"locust-loadtest-{index:04d}@example.test"
        ):
            raise RuntimeError(f"Invalid load-test account at index {index}")
    return accounts

# Load the account pool once; each virtual user will receive a distinct account.
ACCOUNTS = load_accounts()
_account_index = itertools.count()
_account_lock = threading.Lock()

# Assign the next unused account while protecting the shared counter with a lock.
def acquire_account():
    with _account_lock:
        index = next(_account_index)
    if index >= len(ACCOUNTS):
        raise StopUser("No unique test account is available for this virtual user")
    return ACCOUNTS[index]

# Endpoint response validators return True only when the expected data shape is present.
def valid_profile(payload, player_id):
    player = payload.get("player") if isinstance(payload, dict) else None
    return isinstance(player, dict) and player.get("playerId") == player_id

# Check collection structure and consistency between owned monsters and progress counts.
def valid_collection(payload):
    if not isinstance(payload, dict):
        return False
    monsters = payload.get("monsters")
    team = payload.get("team")
    progress = payload.get("progress")
    return (
        isinstance(monsters, list)
        and all(
            isinstance(monster, dict) and isinstance(monster.get("id"), str)
            for monster in monsters
        )
        and isinstance(team, list)
        and all(isinstance(monster_id, str) for monster_id in team)
        and isinstance(progress, dict)
        and type(progress.get("owned")) is int
        and type(progress.get("total")) is int
        and progress["owned"] == len(monsters)
        and progress["total"] >= progress["owned"]
    )

# Ensure the catalog contains at least one monster with a string ID and boolean ownership flag.
def valid_catalog(payload):
    monsters = payload.get("monsters") if isinstance(payload, dict) else None
    return (
        isinstance(monsters, list)
        and bool(monsters)
        and all(
            isinstance(monster, dict)
            and isinstance(monster.get("id"), str)
            and isinstance(monster.get("owned"), bool)
            for monster in monsters
        )
    )

# Validate encounter records and their pagination metadata.
def valid_encounters(payload):
    if not isinstance(payload, dict):
        return False
    encounters = payload.get("encounters")
    pagination = payload.get("pagination")
    return (
        isinstance(encounters, list)
        and all(
            isinstance(encounter, dict)
            and isinstance(encounter.get("battleId"), str)
            and encounter.get("result") in ("win", "loss")
            and isinstance(encounter.get("boss"), dict)
            and isinstance(encounter.get("teamUsed"), list)
            for encounter in encounters
        )
        and isinstance(pagination, dict)
        and type(pagination.get("limit")) is int
        and type(pagination.get("offset")) is int
        and type(pagination.get("total")) is int
        and pagination["total"] >= len(encounters)
    )

# Accept a non-empty tutorial response represented as either an object or a list.
def valid_tutorial(payload):
    return isinstance(payload, (dict, list)) and bool(payload)

# Simulates an authenticated player who only browses the non-battle experience.
class ExplorationUser(HttpUser):
    host = BASE_URL
    wait_time = between(1, 3)
    
    # Configure TLS verification, reserve a unique account, and authenticate this virtual user.
    def on_start(self):
        self.client.verify = str(CA_BUNDLE)
        self.account = acquire_account()
        self.player_id = self.account["playerId"]
        self.monster_ids = []
        self.image_loaded = False
        self.finished = False
        if not self.authenticate():
            self.finished = True

    # Log in, validate the returned player and access token, then store the bearer token.
    def authenticate(self):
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
            # Treat unexpected HTTP status codes and malformed response bodies as failures.
            if response.status_code != 200:
                response.failure(f"expected HTTP 200, received {response.status_code}")
                return False
            try:
                payload = response.json()
            except ValueError:
                response.failure("response is empty or invalid JSON")
                return False

            player = payload.get("player") if isinstance(payload, dict) else None
            token = payload.get("access_token") if isinstance(payload, dict) else None
            expires_in = payload.get("expires_in") if isinstance(payload, dict) else None
            # Confirm that the credentials resolved to this account and that the token is usable.
            if (
                not isinstance(player, dict)
                or player.get("playerId") != self.player_id
                or player.get("email") != self.account["email"]
                or not isinstance(token, str)
                or not token
                or type(expires_in) is not int
                or expires_in <= TOKEN_REFRESH_MARGIN
            ):
                response.failure("login returned an invalid profile, token, or expiry")
                return False
            response.success()

        # Attach the token to subsequent requests and record its expiry using a monotonic clock.
        self.client.headers.update({"Authorization": f"Bearer {token}"})
        self.token_expires_at = time.monotonic() + expires_in
        return True

    # Refresh the access token before it reaches the configured expiry safety margin.
    def ensure_authenticated(self):
        if time.monotonic() >= self.token_expires_at - TOKEN_REFRESH_MARGIN:
            if not self.authenticate():
                self.finished = True

    # Send an authenticated GET request, parse JSON, and validate the endpoint-specific payload.
    def get_json(self, path, metric_name, validator, params=None):
        if self.finished:
            return None
        self.ensure_authenticated()
        if self.finished:
            return None
        with self.client.get(
            path,
            params=params,
            name=metric_name,
            timeout=REQUEST_TIMEOUT,
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"expected HTTP 200, received {response.status_code}")
                return None
            try:
                payload = response.json()
            except ValueError:
                response.failure("response is empty or invalid JSON")
                return None
            if not validator(payload):
                response.failure("response JSON is missing valid endpoint data")
                return None
            response.success()
            return payload

 # Fetch the first monster image at most once per virtual user and verify its content type.
    def read_image_once(self):
        if self.finished or self.image_loaded or not self.monster_ids:
            return
        self.ensure_authenticated()
        if self.finished:
            return
        monster_id = quote(self.monster_ids[0], safe="")
        with self.client.get(
            f"/monsters/{monster_id}/image",
            name="GET /monsters/{monsterId}/image",
            timeout=REQUEST_TIMEOUT,
            catch_response=True,
        ) as response:
            content_type = response.headers.get("Content-Type", "").lower()
            if response.status_code != 200:
                response.failure(f"expected HTTP 200, received {response.status_code}")
            elif not content_type.startswith("image/") or not response.content:
                response.failure("response is not a non-empty image")
            else:
                response.success()
                self.image_loaded = True

    # Locust task weights control the relative frequency of each read operation.
    @task(2)
    def read_profile(self):
        self.get_json(
            f"/players/{self.player_id}",
            "GET /players/{playerId}",
            lambda payload: valid_profile(payload, self.player_id),
        )

    # Read the authenticated player collection.
    @task(3)
    def read_collection(self):
        self.get_json(
            f"/players/{self.player_id}/collection",
            "GET /players/{playerId}/collection",
            valid_collection,
        )

    # Read the monster catalog, retain its IDs, and trigger the one-time image request.
    @task(3)
    def read_catalog(self):
        payload = self.get_json(
            "/monsters",
            "GET /monsters",
            valid_catalog,
            params={"playerId": self.player_id},
        )
        if payload is not None:
            self.monster_ids = [monster["id"] for monster in payload["monsters"]]
            self.read_image_once()

    # Read the first page of the player encounter history (up to 100 records).
    @task(2)
    def read_encounters(self):
        self.get_json(
            f"/players/{self.player_id}/encounters",
            "GET /players/{playerId}/encounters",
            valid_encounters,
            params={"limit": 100, "offset": 0},
        )

    # Read the tutorial endpoint; this task has the lowest configured weight.
    @task(1)
    def read_tutorial(self):
        self.get_json("/tutorial", "GET /tutorial", valid_tutorial)


# Validate the requested user count before the test starts spawning virtual users.
@events.test_start.add_listener
def validate_requested_user_count(environment):
    global _account_index

    # This workload relies on a local runner because account allocation is process-local.
    runner = environment.runner
    if not isinstance(runner, LocalRunner):
        raise RuntimeError("Distributed Locust runs are not supported by this load test")

    # Prevent more virtual users from starting than there are unique test accounts.
    target_user_count = getattr(runner, "target_user_count", None)
    if not isinstance(target_user_count, int) or target_user_count < 1:
        raise RuntimeError("Could not determine a positive requested Locust user count")
    if target_user_count > len(ACCOUNTS):
        raise RuntimeError(
            f"Requested {target_user_count} users but only {len(ACCOUNTS)} accounts exist"
        )

    # Reset allocation at the beginning of each test run.
    with _account_lock:
        _account_index = itertools.count()
