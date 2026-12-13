"""Provision and reuse the dedicated 100-account Locust pool via the test Gateway."""

import json
import logging
import os
import secrets
import sys
import time
from pathlib import Path

import requests


USER_COUNT = 300
EMAIL_PREFIX = "locust-loadtest"
BASE_URL = os.environ.get("LOADTEST_BASE_URL", "https://localhost:5001").rstrip("/")
CA_BUNDLE = Path(
    os.environ.get(
        "LOADTEST_CA_BUNDLE",
        Path(__file__).with_name("secrets") / "ca-bundle.pem",
    )
).expanduser()
USERS_FILE = Path(
    os.environ.get(
        "LOADTEST_USERS_FILE",
        Path(__file__).with_name(".loadtest_users.json"),
    )
).expanduser()
REQUEST_TIMEOUT = (5, 35)
MAX_ATTEMPTS = 5
BACKOFF_SECONDS = 1
LOGGER = logging.getLogger("loadtest-accounts")


class LoadTestError(Exception):
    """A load-test setup error that can be acted on."""


def retry_delay(response, attempt):
    if response is not None:
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                return max(1, int(retry_after))
            except ValueError:
                pass
    return BACKOFF_SECONDS * (2 ** (attempt - 1))


def save_users(users):
    USERS_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = USERS_FILE.with_name(USERS_FILE.name + ".tmp")
    try:
        with temporary_path.open("w", encoding="utf-8") as output:
            json.dump({"users": users}, output, indent=2)
            output.write("\n")
        temporary_path.chmod(0o600)
        temporary_path.replace(USERS_FILE)
        USERS_FILE.chmod(0o600)
    finally:
        temporary_path.unlink(missing_ok=True)


def load_users():
    if not USERS_FILE.exists():
        return []
    try:
        with USERS_FILE.open(encoding="utf-8") as source:
            data = json.load(source)
    except (OSError, json.JSONDecodeError) as exc:
        raise LoadTestError(f"Could not read account file {USERS_FILE}: {exc}") from exc

    users = data.get("users") if isinstance(data, dict) else None
    if not isinstance(users, list) or len(users) > USER_COUNT:
        raise LoadTestError(f"Account file has an invalid user list: {USERS_FILE}")
    for index, user in enumerate(users, start=1):
        if (
            not isinstance(user, dict)
            or any(not isinstance(user.get(key), str) or not user[key] for key in ("email", "password", "playerId"))
            or user["email"] != account_email(index)
        ):
            raise LoadTestError(f"Account entry {index} is invalid in {USERS_FILE}")
    return users


def account_email(index):
    return f"{EMAIL_PREFIX}-{index:04d}@example.test"


def parse_login(response, expected_email):
    try:
        data = response.json()
    except ValueError as exc:
        raise LoadTestError("Gateway returned invalid JSON during login") from exc
    player = data.get("player") if isinstance(data, dict) else None
    if (
        not isinstance(player, dict)
        or player.get("email") != expected_email
        or not isinstance(player.get("playerId"), str)
        or not player["playerId"]
        or not isinstance(data.get("access_token"), str)
        or not data["access_token"]
    ):
        raise LoadTestError(f"Gateway returned an invalid login profile for {expected_email}")
    return player["playerId"]


def login_existing(session, email, password):
    """Return the account ID if it exists; return None only for invalid credentials."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        response = None
        try:
            response = session.post(
                f"{BASE_URL}/auth/login",
                json={"email": email, "password": password},
                timeout=REQUEST_TIMEOUT,
            )
        except requests.RequestException as exc:
            if attempt == MAX_ATTEMPTS:
                raise LoadTestError(f"Login check failed for {email}: {exc}") from exc
            time.sleep(retry_delay(None, attempt))
            continue

        if response.status_code == 200:
            return parse_login(response, email)
        if response.status_code in (401, 404):
            return None
        if response.status_code == 429 or 500 <= response.status_code <= 599:
            if attempt == MAX_ATTEMPTS:
                raise LoadTestError(
                    f"Login check failed for {email}: HTTP {response.status_code}"
                )
            time.sleep(retry_delay(response, attempt))
            continue
        raise LoadTestError(
            f"Login check failed for {email}: HTTP {response.status_code} "
            f"({response.text[:200]})"
        )
    raise LoadTestError(f"Login check exhausted retries for {email}")


def register_account(session, email, nickname, password):
    payload = {"email": email, "password": password, "nickname": nickname}
    for attempt in range(1, MAX_ATTEMPTS + 1):
        response = None
        try:
            response = session.post(
                f"{BASE_URL}/players",
                json=payload,
                timeout=REQUEST_TIMEOUT,
            )
        except requests.RequestException as exc:
            existing_id = login_existing(session, email, password)
            if existing_id:
                return existing_id
            if attempt == MAX_ATTEMPTS:
                raise LoadTestError(
                    f"Registration failed for {email} after {MAX_ATTEMPTS} attempts: {exc}"
                ) from exc
            time.sleep(retry_delay(None, attempt))
            continue

        if response.status_code == 201:
            try:
                player_id = response.json()["player"]["playerId"]
            except (ValueError, KeyError, TypeError) as exc:
                existing_id = login_existing(session, email, password)
                if existing_id:
                    return existing_id
                raise LoadTestError(
                    f"Registration for {email} returned an invalid player profile"
                ) from exc
            if not isinstance(player_id, str) or not player_id:
                raise LoadTestError(f"Registration for {email} returned an invalid player ID")
            return player_id

        if response.status_code == 409:
            existing_id = login_existing(session, email, password)
            if existing_id:
                return existing_id
            raise LoadTestError(
                f"Registration conflict for {email}; the account cannot be authenticated"
            )

        if response.status_code == 429 or 500 <= response.status_code <= 599:
            existing_id = login_existing(session, email, password)
            if existing_id:
                return existing_id
            if attempt == MAX_ATTEMPTS:
                raise LoadTestError(
                    f"Registration failed for {email}: HTTP {response.status_code}"
                )
            time.sleep(retry_delay(response, attempt))
            continue

        raise LoadTestError(
            f"Registration failed for {email}: HTTP {response.status_code} "
            f"({response.text[:200]})"
        )
    raise LoadTestError(f"Registration exhausted retries for {email}")


def get_password(existing_users):
    if existing_users:
        return existing_users[0]["password"]
    return secrets.token_urlsafe(24)


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    if not BASE_URL.startswith("https://"):
        raise LoadTestError("LOADTEST_BASE_URL must use HTTPS")
    if not CA_BUNDLE.is_file():
        raise LoadTestError(f"Gateway CA bundle not found: {CA_BUNDLE}")

    users = load_users()
    password = get_password(users)
    session = requests.Session()
    session.verify = str(CA_BUNDLE)
    session.headers.update({"Accept": "application/json"})

    reused_count = 0
    created_count = 0
    for index in range(1, USER_COUNT + 1):
        email = account_email(index)
        nickname = f"LT{index:04d}"
        existing_entry = users[index - 1] if index <= len(users) else None
        player_id = login_existing(session, email, password)

        if player_id is None:
            player_id = register_account(session, email, nickname, password)
            created_count += 1
            LOGGER.info("Created account %d/%d: %s", index, USER_COUNT, email)
        elif existing_entry and player_id != existing_entry["playerId"]:
            raise LoadTestError(
                f"Account ID mismatch for {email}; refusing to rewrite the saved pool"
            )
        else:
            reused_count += 1
            if reused_count % 10 == 0:
                LOGGER.info(
                    "Reused %d/%d existing accounts", reused_count, USER_COUNT
                )

        if existing_entry:
            users[index - 1] = {
                "email": email,
                "password": password,
                "playerId": player_id,
            }
        else:
            users.append(
                {"email": email, "password": password, "playerId": player_id}
            )
        save_users(users)

    LOGGER.info(
        "Account pool ready: %d reused, %d created; credentials saved in %s",
        reused_count,
        created_count,
        USERS_FILE,
    )


if __name__ == "__main__":
    try:
        main()
    except LoadTestError as exc:
        LOGGER.error("%s", exc)
        sys.exit(1)
