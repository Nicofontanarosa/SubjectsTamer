"""Prepara un database SQLite isolato per i component test di Player Manager.

Eseguito dal container seed prima di avviare il servizio, sullo stesso volume.
Non utilizzare su database di produzione: elimina tutte le righe di players.
"""

from database import Database

CREATED_AT = "2026-11-17T12:00:00+00:00"

# ID stabili: stessi valori usati dall'ambiente Bruno.
PLAYERS = (
    ("test-player-123", "TestPlayer", "ranger", "Initial profile"),
    ("test-player-secondary", "ExistingPlayer", "mage", "Secondary account"),
    ("test-player-delete", "DeletePlayer", "warrior", "To be deleted"),
    ("test-player-failed-delete", "FailDeletePlayer", "ranger", "Must survive a failed cleanup"),
)

Database.initialize_database()
with Database() as db:
    db.execute("DELETE FROM players")
    for player_id, nickname, avatar, bio in PLAYERS:
        db.insert_player(player_id, nickname, avatar, bio, CREATED_AT)

print(f"Seeded {len(PLAYERS)} players in isolated test database")
