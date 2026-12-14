
"""Provision and reuse the dedicated 150-account Locust pool via the test Gateway."""

import json
import logging
import os
import secrets
import sys
import time
from pathlib import Path

import requests

# Account pool configuration
USER_COUNT = 150
EMAIL_PREFIX = "locust-loadtest"
BASE_URL = os.environ.get("LOADTEST_BASE_URL", "https://localhost:5001").rstrip("/")

# TLS certificate and local account storage paths
CA_BUNDLE = Path(
    os.environ.get(
        "LOADTEST_CA_BUNDLE",
        Path(__file__).resolve().parents[2] / "secrets" / "ca-bundle.pem",
    )
).expanduser()
USERS_FILE = Path(
    os.environ.get(
        "LOADTEST_USERS_FILE",
        Path(__file__).with_name(".loadtest_users.json"),
    )
).expanduser()

# HTTP retry and timeout configuration
REQUEST_TIMEOUT = (5, 35)
MAX_ATTEMPTS = 5
BACKOFF_SECONDS = 1
LOGGER = logging.getLogger("loadtest-accounts")

class LoadTestError(Exception):
    """Raised when account provisioning cannot continue safely."""

def retry_delay(response, attempt):
    """Calculate retry delay using Retry-After or exponential backoff."""
    if response is not None:
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                return max(1, int(retry_after))
            except ValueError:
                pass
    return BACKOFF_SECONDS * (2 ** (attempt - 1))

def save_users(users):
    """Persist account credentials securely using an atomic file replacement."""
    USERS_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = USERS_FILE.with_name(USERS_FILE.name + ".tmp")
    try:
        # Write the updated account pool to a temporary file
        with temporary_path.open("w", encoding="utf-8") as output:
            json.dump({"users": users}, output, indent=2)
            output.write("\n")

        # Restrict file access to the current user
        temporary_path.chmod(0o600)

        # Atomically replace the previous account file
        temporary_path.replace(USERS_FILE)
        USERS_FILE.chmod(0o600)
    finally:
        # Remove any leftover temporary file
        temporary_path.unlink(missing_ok=True)

def load_users():
    """Load and validate previously provisioned accounts."""
    if not USERS_FILE.exists():
        return []
    try:
        with USERS_FILE.open(encoding="utf-8") as source:
            data = json.load(source)
    except (OSError, json.JSONDecodeError) as exc:
        raise LoadTestError(f"Could not read account file {USERS_FILE}: {exc}") from exc

    # Validate the account list and its expected structure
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
    """Generate a unique email address for each load-test account."""
    return f"{EMAIL_PREFIX}-{index:04d}@example.test"

def parse_login(response, expected_email):
    """Validate the Gateway login response and extract the player ID."""
    try:
        data = response.json()
    except ValueError as exc:
        raise LoadTestError("Gateway returned invalid JSON during login") from exc
    player = data.get("player") if isinstance(data, dict) else None

    # Ensure the returned profile matches the requested account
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
    """Authenticate an existing account; return None for invalid credentials."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        response = None
        try:
            # Check whether the account can be authenticated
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

        # Successful login: validate the profile and return its ID
        if response.status_code == 200:
            return parse_login(response, email)

        # Invalid credentials or missing account
        if response.status_code in (401, 404):
            return None

        # Retry temporary server errors and rate limits
        if response.status_code == 429 or 500 <= response.status_code <= 599:
            if attempt == MAX_ATTEMPTS:
                raise LoadTestError(
                    f"Login check failed for {email}: HTTP {response.status_code}"
                )
            time.sleep(retry_delay(response, attempt))
            continue

        # Stop on unexpected HTTP errors
        raise LoadTestError(
            f"Login check failed for {email}: HTTP {response.status_code} "
            f"({response.text[:200]})"
        )
    raise LoadTestError(f"Login check exhausted retries for {email}")

def register_account(session, email, nickname, password):
    """Register a new account and recover its ID if registration already succeeded."""
    payload = {"email": email, "password": password, "nickname": nickname}
    for attempt in range(1, MAX_ATTEMPTS + 1):
        response = None
        try:
            # Submit a new account registration request
            response = session.post(
                f"{BASE_URL}/players",
                json=payload,
                timeout=REQUEST_TIMEOUT,
            )
        except requests.RequestException as exc:
            # Recover from uncertain outcomes by checking whether login succeeds
            existing_id = login_existing(session, email, password)
            if existing_id:
                return existing_id
            if attempt == MAX_ATTEMPTS:
                raise LoadTestError(
                    f"Registration failed for {email} after {MAX_ATTEMPTS} attempts: {exc}"
                ) from exc
            time.sleep(retry_delay(None, attempt))
            continue

        # Registration succeeded: extract the newly created player ID
        if response.status_code == 201:
            try:
                player_id = response.json()["player"]["playerId"]
            except (ValueError, KeyError, TypeError) as exc:
                # Check whether the account was created despite an invalid response
                existing_id = login_existing(session, email, password)
                if existing_id:
                    return existing_id
                raise LoadTestError(
                    f"Registration for {email} returned an invalid player profile"
                ) from exc
            if not isinstance(player_id, str) or not player_id:
                raise LoadTestError(f"Registration for {email} returned an invalid player ID")
            return player_id

        # Handle duplicate registrations by authenticating the existing account
        if response.status_code == 409:
            existing_id = login_existing(session, email, password)
            if existing_id:
                return existing_id
            raise LoadTestError(
                f"Registration conflict for {email}; the account cannot be authenticated"
            )

        # Retry temporary failures after checking whether registration succeeded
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

        # Stop on unexpected registration errors
        raise LoadTestError(
            f"Registration failed for {email}: HTTP {response.status_code} "
            f"({response.text[:200]})"
        )
    raise LoadTestError(f"Registration exhausted retries for {email}")

def get_password(existing_users):
    """Reuse the stored pool password or generate a new secure password."""
    if existing_users:
        return existing_users[0]["password"]
    return secrets.token_urlsafe(24)

def main():
    """Provision, validate, and persist the complete Locust account pool."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    # Enforce HTTPS and verify that the Gateway CA certificate is available
    if not BASE_URL.startswith("https://"):
        raise LoadTestError("LOADTEST_BASE_URL must use HTTPS")
    if not CA_BUNDLE.is_file():
        raise LoadTestError(f"Gateway CA bundle not found: {CA_BUNDLE}")

    # Load previously saved accounts and determine the shared password
    users = load_users()
    password = get_password(users)

    # Configure a reusable HTTP session with TLS certificate verification
    session = requests.Session()
    session.verify = str(CA_BUNDLE)
    session.headers.update({"Accept": "application/json"})

    # Track reused and newly created accounts
    reused_count = 0
    created_count = 0

    # Process every account in the dedicated load-test pool
    for index in range(1, USER_COUNT + 1):
        email = account_email(index)
        nickname = f"LT{index:04d}"
        existing_entry = users[index - 1] if index <= len(users) else None

        # Attempt to authenticate before creating a new account
        player_id = login_existing(session, email, password)

        if player_id is None:
            # Register the account if authentication fails
            player_id = register_account(session, email, nickname, password)
            created_count += 1
            LOGGER.info("Created account %d/%d: %s", index, USER_COUNT, email)

        elif existing_entry and player_id != existing_entry["playerId"]:
            # Prevent unexpected changes to previously stored account identities
            raise LoadTestError(
                f"Account ID mismatch for {email}; refusing to rewrite the saved pool"
            )

        else:
            # Reuse the successfully authenticated account
            reused_count += 1
            if reused_count % 10 == 0:
                LOGGER.info(
                    "Reused %d/%d existing accounts", reused_count, USER_COUNT
                )

        # Update the local account pool with the verified player ID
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

        # Persist progress after each processed account
        save_users(users)

    # Report the final provisioning results
    LOGGER.info(
        "Account pool ready: %d reused, %d created; credentials saved in %s",
        reused_count,
        created_count,
        USERS_FILE,
    )

if __name__ == "__main__":
    # Handle expected provisioning errors with a clean exit
    try:
        main()
    except LoadTestError as exc:
        LOGGER.error("%s", exc)
        sys.exit(1)
