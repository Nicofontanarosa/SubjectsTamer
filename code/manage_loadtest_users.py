"""Create and remove temporary load-test accounts through the public API Gateway."""

import argparse
import getpass
import json
import logging
import os
import re
import sys
from datetime import datetime
from pathlib import Path

import requests

LOGGER = logging.getLogger("loadtest-users")
DEFAULT_BASE_URL = os.environ.get("LOADTEST_BASE_URL", "https://localhost:5000")
DEFAULT_CA_BUNDLE = os.environ.get(
    "LOADTEST_CA_BUNDLE", str(Path(__file__).with_name("secrets") / "ca-bundle.pem")
)
DEFAULT_USERS_FILE = os.environ.get(
    "LOADTEST_USERS_FILE", str(Path(__file__).with_name("loadtest_users.json"))
)
REQUEST_TIMEOUT = 15
EXPECTED_USER_FIELDS = {"email", "password", "playerId"}


class LoadtestError(Exception):
    """An expected, actionable load-test account management error."""


def save_users(path, users):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(path.name + ".tmp")
    try:
        # Replace the snapshot only after the full JSON document has been written.
        with temporary_path.open("w", encoding="utf-8") as users_file:
            json.dump({"users": users}, users_file, indent=2)
            users_file.write("\n")
        # Passwords are stored in this local file for Locust login; restrict access where possible.
        try:
            temporary_path.chmod(0o600)
        except OSError:
            LOGGER.warning("Could not restrict permissions on %s", temporary_path)
        temporary_path.replace(path)
        try:
            path.chmod(0o600)
        except OSError:
            LOGGER.warning("Could not restrict permissions on %s", path)
    finally:
        if temporary_path.exists():
            temporary_path.unlink()


def load_users(path):
    """Read and validate the saved credentials before cleanup or a load test."""
    try:
        with path.open(encoding="utf-8") as users_file:
            data = json.load(users_file)
    except FileNotFoundError as exc:
        raise LoadtestError(f"Users file not found: {path}") from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise LoadtestError(f"Could not read users file {path}: {exc}") from exc

    users = data.get("users") if isinstance(data, dict) else None
    if not isinstance(users, list):
        raise LoadtestError(f"Users file has an invalid format: {path}")
    for index, user in enumerate(users):
        if (
            not isinstance(user, dict)
            or not EXPECTED_USER_FIELDS.issubset(user)
            or any(not isinstance(user[field], str) or not user[field] for field in EXPECTED_USER_FIELDS)
        ):
            raise LoadtestError(f"User entry {index + 1} has invalid or missing required fields")
    return users


def make_session(ca_bundle):
    """Create an HTTPS client that trusts the project's local CA bundle."""
    if not ca_bundle.is_file():
        raise LoadtestError(
            f"CA bundle not found: {ca_bundle}. Generate the project certificates first."
        )
    session = requests.Session()
    session.verify = str(ca_bundle)
    session.headers.update({"Accept": "application/json"})
    return session


def get_password():
    """Use a configured password or prompt without echoing it to the terminal."""
    password = os.environ.get("LOADTEST_PASSWORD")
    if password is None:
        password = getpass.getpass("Password for all load-test accounts (min. 10 chars): ")
        confirmation = getpass.getpass("Confirm password: ")
        if password != confirmation:
            raise LoadtestError("The passwords do not match")
    if len(password) < 10:
        raise LoadtestError("LOADTEST_PASSWORD must contain at least 10 characters")
    return password


def create_users(session, base_url, path, count, prefix, password):
    """Register accounts via POST /players and persist each successful registration."""
    if path.exists():
        raise LoadtestError(
            f"{path} already exists. Clean up that pool before creating another one."
        )
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,20}", prefix):
        raise LoadtestError("Prefix must contain 1-20 letters, digits, '_' or '-'")

    users = []
    for index in range(1, count + 1):
        email = f"{prefix.lower()}-{index:04d}@example.test"
        nickname = f"LT{prefix}{index:04d}"
        # These are the required fields in the Gateway's public registration contract.
        payload = {
            "email": email,
            "password": password,
            "nickname": nickname,
        }
        try:
            response = session.post(
                f"{base_url}/players",
                json=payload,
                timeout=REQUEST_TIMEOUT,
            )
        except requests.RequestException as exc:
            if users:
                save_users(path, users)
            progress = (
                f"The {len(users)} created accounts are recorded in {path}."
                if users
                else "No accounts were created; no users file was written."
            )
            raise LoadtestError(
                f"Registration stopped at account {index}/{count}: {exc}. "
                f"{progress}"
            ) from exc

        if response.status_code != 201:
            if users:
                save_users(path, users)
            details = response.text[:300].replace("\n", " ")
            progress = (
                f"The {len(users)} created accounts are recorded in {path}."
                if users
                else "No accounts were created; no users file was written."
            )
            raise LoadtestError(
                f"Registration failed for {email}: HTTP {response.status_code} "
                f"({details}). {progress}"
            )
        try:
            player = response.json()["player"]
            player_id = player["playerId"]
            if not isinstance(player_id, str) or not player_id:
                raise ValueError("playerId is empty or not a string")
        except (ValueError, KeyError, TypeError) as exc:
            if users:
                save_users(path, users)
            progress = (
                f"The {len(users)} previously created accounts are recorded in {path}."
                if users
                else "No usable account pool was written."
            )
            raise LoadtestError(
                f"Registration for {email} returned an invalid player profile. "
                f"{progress}"
            ) from exc

        users.append(
            {
                "email": email,
                "password": password,
                "nickname": nickname,
                "playerId": player_id,
            }
        )
        # Save after each success so a later failure still leaves cleanup information.
        save_users(path, users)
        if index % 10 == 0 or index == count:
            LOGGER.info("Created %d/%d load-test accounts", index, count)

    LOGGER.info("Created %d accounts; credentials and player IDs saved to %s", count, path)


def cleanup_users(session, base_url, path):
    """Delete saved accounts; preserve failures so cleanup can be retried."""
    users = load_users(path)
    remaining = []
    deleted = 0
    for index, user in enumerate(users, start=1):
        player_id = user["playerId"]
        try:
            login_response = session.post(
                f"{base_url}/auth/login",
                json={
                    "email": user["email"],
                    "password": user["password"],
                },
                timeout=REQUEST_TIMEOUT,
            )
        except requests.RequestException as exc:
            LOGGER.error("Could not log in for player %s: %s", player_id, exc)
            remaining.append(user)
            continue

        if login_response.status_code == 404:
            deleted += 1
            LOGGER.info("Player %s is already absent", player_id)
            if index % 10 == 0 or index == len(users):
                LOGGER.info("Processed %d/%d accounts", index, len(users))
            continue
        if login_response.status_code != 200:
            details = login_response.text[:300].replace("\n", " ")
            LOGGER.error(
                "Could not log in for player %s: HTTP %s (%s)",
                player_id,
                login_response.status_code,
                details,
            )
            remaining.append(user)
            if index % 10 == 0 or index == len(users):
                LOGGER.info("Processed %d/%d accounts", index, len(users))
            continue

        try:
            access_token = login_response.json()["access_token"]
            if not isinstance(access_token, str) or not access_token:
                raise ValueError("access_token is empty or not a string")
        except (ValueError, KeyError, TypeError) as exc:
            LOGGER.error("Could not log in for player %s: invalid login response: %s", player_id, exc)
            remaining.append(user)
            if index % 10 == 0 or index == len(users):
                LOGGER.info("Processed %d/%d accounts", index, len(users))
            continue

        try:
            response = session.delete(
                f"{base_url}/players/{player_id}",
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=REQUEST_TIMEOUT,
            )
        except requests.RequestException as exc:
            LOGGER.error("Could not delete player %s: %s", player_id, exc)
            remaining.append(user)
            continue

        # A missing account is already clean; other statuses may need a later retry.
        if response.status_code in (204, 404):
            deleted += 1
        else:
            details = response.text[:300].replace("\n", " ")
            LOGGER.error(
                "Could not delete player %s: HTTP %s (%s)",
                player_id,
                response.status_code,
                details,
            )
            remaining.append(user)
        if index % 10 == 0 or index == len(users):
            LOGGER.info("Processed %d/%d accounts", index, len(users))

    if remaining:
        save_users(path, remaining)
        raise LoadtestError(
            f"Deleted {deleted}/{len(users)} accounts. {len(remaining)} accounts remain "
            f"recorded in {path}; rerun cleanup to retry."
        )

    path.unlink(missing_ok=True)
    LOGGER.info("Deleted %d accounts; removed %s", deleted, path)


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="HTTPS API Gateway URL")
    parser.add_argument("--ca-bundle", default=DEFAULT_CA_BUNDLE, help="Local trusted CA PEM")
    parser.add_argument("--users-file", default=DEFAULT_USERS_FILE, help="Local credentials file")
    subparsers = parser.add_subparsers(dest="command", required=True)

    create_parser = subparsers.add_parser("create", help="Create a pool of test users")
    create_parser.add_argument("--count", type=int, default=120)
    create_parser.add_argument(
        "--prefix",
        default="locust" + datetime.now().strftime("%y%m%d%H%M%S"),
        help="Recognizable email/nickname prefix (1-20 letters, digits, '_' or '-')",
    )
    subparsers.add_parser("cleanup", help="Delete users in the saved pool")
    return parser


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    parser = build_parser()
    args = parser.parse_args()

    if not args.base_url.startswith("https://"):
        parser.error("--base-url must use HTTPS")
    if args.command == "create" and args.count < 1:
        parser.error("--count must be a positive integer")

    path = Path(args.users_file).expanduser().resolve()
    ca_bundle = Path(args.ca_bundle).expanduser().resolve()
    try:
        password = get_password() if args.command == "create" else None
        with make_session(ca_bundle) as session:
            if args.command == "create":
                create_users(
                    session,
                    args.base_url.rstrip("/"),
                    path,
                    args.count,
                    args.prefix,
                    password,
                )
            else:
                cleanup_users(session, args.base_url.rstrip("/"), path)
    except LoadtestError as exc:
        LOGGER.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
