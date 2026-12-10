"""Accesso al database SQLite dell'Authenticator."""

import os
import sqlite3
from pathlib import Path

from common.secure_data import (
    DataProtectionError,
    decrypt_text,
    encrypt_text,
    lookup_digest,
    validate_data_key,
)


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
        self.connection.execute("PRAGMA secure_delete = ON")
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
            db.connection.execute("PRAGMA journal_mode = WAL")
            try:
                validate_data_key()
                db.connection.execute("BEGIN IMMEDIATE")
                db.connection.execute("""
                    CREATE TABLE IF NOT EXISTS credentials (
                        player_id TEXT PRIMARY KEY,
                        email_ciphertext TEXT,
                        email_lookup TEXT UNIQUE,
                        password_hash_ciphertext TEXT NOT NULL,
                        account_status TEXT NOT NULL CHECK(account_status IN ('pending','active','rolling_back','deleting')),
                        role TEXT NOT NULL DEFAULT 'player',
                        CHECK((email_ciphertext IS NULL) = (email_lookup IS NULL)),
                        CHECK(email_ciphertext IS NOT NULL OR account_status = 'deleting')
                    )
                """)
                db.connection.execute("""
                    CREATE TABLE IF NOT EXISTS sessions (
                        session_id TEXT PRIMARY KEY,
                        player_id TEXT NOT NULL REFERENCES credentials(player_id) ON DELETE CASCADE,
                        created_at INTEGER NOT NULL,
                        expires_at INTEGER NOT NULL,
                        revoked_at INTEGER
                    )
                """)
                db.connection.execute("CREATE INDEX IF NOT EXISTS sessions_player ON sessions(player_id)")
                db.connection.commit()
            except DataProtectionError as exc:
                db.connection.rollback()
                raise RuntimeError(
                    "Authenticator data-encryption key is unavailable"
                ) from exc

    def find_credential(self, email):
        lookup = lookup_digest("email", email)
        row = self.fetch_one(
            "SELECT * FROM credentials WHERE email_lookup = ?", (lookup,)
        )
        if row is None:
            return None
        credential = dict(row)
        try:
            credential["email"] = decrypt_text(credential.pop("email_ciphertext"))
            credential["password_hash"] = decrypt_text(
                credential.pop("password_hash_ciphertext")
            )
        except DataProtectionError as exc:
            raise self.Error("Stored credential data could not be decrypted") from exc
        return credential

    @staticmethod
    def decrypt_email(ciphertext):
        try:
            return decrypt_text(ciphertext)
        except DataProtectionError as exc:
            raise sqlite3.DatabaseError(
                "Stored credential data could not be decrypted"
            ) from exc

    def insert_credential(self, player_id, email, password_hash, account_status, role):
        try:
            return self.execute("""
                INSERT INTO credentials
                (player_id, email_ciphertext, email_lookup, password_hash_ciphertext, account_status, role)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                player_id,
                encrypt_text(email),
                lookup_digest("email", email),
                encrypt_text(password_hash),
                account_status,
                role,
            ))
        except DataProtectionError as exc:
            raise self.Error("Credential data could not be encrypted") from exc
