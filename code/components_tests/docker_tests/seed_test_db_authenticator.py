"""Prepara un database SQLite isolato per i component test di Authenticator.

Eseguito dal container seed prima di avviare il servizio, sullo stesso volume.
Non utilizzare su database di produzione: elimina tutte le righe di credentials e le sessioni associate.
"""

from authenticator.database import Database
from authenticator.component.passwords import hash_password

TEST_PASSWORD = "TestPassword123!"

# ID stabili: stessi valori usati dall'ambiente Bruno.
PLAYERS = (
    ("test-player-123", "player.test@example.com"),
    ("test-player-secondary", "player.second@example.com"),
    ("test-player-delete", "player.delete@example.com"),
    ("test-player-failed-delete", "player.faildelete@example.com"),
)

Database.initialize_database()
with Database() as db:
    db.execute("DELETE FROM credentials")
    db.execute_many(
        """INSERT INTO credentials
           (player_id, email, password_hash, account_status, role)
           VALUES (?, ?, ?, ?, ?)""",
        [(player_id, email, hash_password(TEST_PASSWORD), "active", "player") for player_id, email in PLAYERS],
    )

print(f"Seeded {len(PLAYERS)} players in isolated test database")
