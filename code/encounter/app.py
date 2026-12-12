import logging
import sqlite3

from flask import Flask

from common.game import load_catalog
from common.storage import connect
from routes.encounters import encounters_bp
from routes.health import health_bp

from common.service_auth import protect
from common.secure import harden

app = Flask(__name__)

# Apply security configurations and HTTP security protections to the application.
harden(app)

# Protect the Encounter service endpoints using service authentication.
protect(app, "encounter")

# Set the application logging level to INFO.
app.logger.setLevel(logging.INFO)

# Load the card catalog and the monster data into the application configuration.
app.config["CATALOG"], app.config["MONSTERS"] = load_catalog()

# Creates the encounters table and its index.
def initialize_database():
    try:
        with connect("encounters.sqlite") as db:

            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS encounters (
                    battle_id TEXT PRIMARY KEY,
                    player_id TEXT NOT NULL,
                    boss_id TEXT NOT NULL,
                    team_json TEXT NOT NULL,
                    result TEXT NOT NULL CHECK(result IN ('win', 'loss')),
                    outcome TEXT NOT NULL,
                    turns INTEGER NOT NULL,
                    started_at TEXT NOT NULL,
                    completed_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS encounter_player_date
                    ON encounters(player_id, completed_at DESC);
                """
            )
    except sqlite3.Error:
        app.logger.exception("Failed to initialize the encounters database")
        raise

# Register the encounters blueprint to expose the encounter-related endpoints.
app.register_blueprint(encounters_bp)

# Register the health blueprint to expose the service health check endpoint.
app.register_blueprint(health_bp)

# Initialize the database when the application starts.
initialize_database()
