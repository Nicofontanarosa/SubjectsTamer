"""Configuration shared by the Gateway components."""

import os


# Local SQLite counters are shared by both Gunicorn workers, not stored per process.
RATE_LIMIT_DB = os.getenv("RATE_LIMIT_DB", "/tmp/gateway-rate-limit.sqlite")
RATE_WINDOW = 60
LOGIN_LIMIT = int(os.getenv("LOGIN_RATE_LIMIT", "60"))
REGISTRATION_LIMIT = int(os.getenv("REGISTRATION_RATE_LIMIT", "20"))
if LOGIN_LIMIT < 1 or REGISTRATION_LIMIT < 1:
    raise ValueError("Rate limits must be positive")
AUTHENTICATOR_URL = os.environ.get("AUTHENTICATOR_URL", "https://authenticator:5005").rstrip("/")
PLAYER_MANAGER_URL = os.environ.get("PLAYER_MANAGER_URL", "https://player-manager:5005").rstrip("/")
COLLECTOR_URL = os.environ.get("COLLECTOR_URL", "https://collector:5005").rstrip("/")
GAME_MANAGER_URL = os.environ.get("GAME_MANAGER_URL", "https://game-manager:5005").rstrip("/")
ENCOUNTER_URL = os.environ.get("ENCOUNTER_URL", "https://encounter:5005").rstrip("/")
REQUEST_TIMEOUT = 8
CA_BUNDLE = os.environ.get("CA_BUNDLE", "/run/secrets/ca")
CORS_ORIGINS = {
    origin.strip()
    for origin in os.environ.get(
        "CORS_ORIGINS", "https://localhost:8000,https://127.0.0.1:8000"
    ).split(",")
    if origin.strip()
}
