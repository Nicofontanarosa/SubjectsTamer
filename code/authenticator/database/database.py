"""Accesso al database SQLite dell'Authenticator."""

import os
import sqlite3
from pathlib import Path


class Database:
    # riportiamo le eccezioni originali di sqlite, usate dalle componenti.
    Error = sqlite3.Error
    IntegrityError = sqlite3.IntegrityError

    # __enter__ e __exit__ permettono di utilizzare: with Database() as db.
    # apriamo una connessione per ogni blocco with, senza condividerla tra richieste.
    def __enter__(self):
        # AUTH_DATA_DIR arriva da docker compose; il database si trova in /data/auth.sqlite.
        path = Path(os.getenv("AUTH_DATA_DIR", "/data")) / "auth.sqlite"
        path.parent.mkdir(parents=True, exist_ok=True)

        # apre il file sqlite, creandolo se ancora non esiste.
        # timeout=10 indica quanto aspettare per ottenere un lock sul database.
        self.connection = sqlite3.connect(path, timeout=10)
        self.connection.row_factory = sqlite3.Row  # permette row["player_id"] invece di row[1].
        self.connection.execute("PRAGMA foreign_keys = ON")
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        # all'uscita dal with confermiamo le modifiche oppure le annulliamo.
        try:
            if exc_type is None:
                self.connection.commit()
            else:
                self.connection.rollback()  # annulla le modifiche non ancora confermate.
        finally:
            self.connection.close()  # chiudiamo comunque la connessione.

    def execute(self, query, parameters=()):
        # INSERT, UPDATE e DELETE: restituisce il numero di righe interessate.
        # i ? della query vengono riempiti con i parametri, senza concatenare stringhe sql.
        cursor = self.connection.execute(query, parameters)
        try:
            return cursor.rowcount
        finally:
            cursor.close()

    def execute_many(self, query, parameters):
        # esegue la stessa istruzione sql su più gruppi di parametri.
        cursor = self.connection.executemany(query, parameters)
        try:
            return cursor.rowcount
        finally:
            cursor.close()

    def fetch_one(self, query, parameters=()):
        # restituisce una sola riga sqlite3.Row oppure None.
        cursor = self.connection.execute(query, parameters)
        try:
            return cursor.fetchone()
        finally:
            cursor.close()

    def fetch_all(self, query, parameters=()):
        # restituisce una lista di righe, eventualmente vuota.
        cursor = self.connection.execute(query, parameters)
        try:
            return cursor.fetchall()
        finally:
            cursor.close()

    @staticmethod
    def initialize_database():
        with Database() as db:
            db.execute("PRAGMA journal_mode = WAL")
            columns = {row["name"] for row in db.fetch_all("PRAGMA table_info(credentials)")}
            if columns and ("email" not in columns or db.fetch_one(
                "SELECT 1 FROM sqlite_master WHERE name = 'pending_registrations'"
            )):
                raise RuntimeError("Run the offline credential migration before starting")
            db.execute("""
                CREATE TABLE IF NOT EXISTS credentials (
                    player_id TEXT PRIMARY KEY,
                    email TEXT UNIQUE,
                    password_hash TEXT NOT NULL,
                    account_status TEXT NOT NULL CHECK(account_status IN ('pending','active','rolling_back','deleting')),
                    role TEXT NOT NULL DEFAULT 'player',
                    CHECK(email IS NOT NULL OR account_status = 'deleting')
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    player_id TEXT NOT NULL REFERENCES credentials(player_id) ON DELETE CASCADE,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    revoked_at INTEGER
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS sessions_player ON sessions(player_id)")
