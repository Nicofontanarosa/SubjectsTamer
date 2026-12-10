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
harden(app)
protect(app, "encounter")
app.logger.setLevel(logging.INFO)
app.config["CATALOG"], app.config["MONSTERS"] = load_catalog()


#Crea se non esistono, la tabella degli incontri e l'indice per le ricerche.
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


app.register_blueprint(encounters_bp)
app.register_blueprint(health_bp)

initialize_database()
