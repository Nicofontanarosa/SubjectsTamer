"""Accesso al database SQLite del Player Manager."""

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
        # DATA_DIR arriva da docker compose; il database si trova in /data/players.sqlite.
        path = Path(os.getenv("DATA_DIR", "/data")) / "players.sqlite"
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
                    CREATE TABLE IF NOT EXISTS players (
                        player_id TEXT PRIMARY KEY,
                        nickname TEXT NOT NULL,
                        nickname_lookup TEXT NOT NULL UNIQUE,
                        avatar TEXT NOT NULL,
                        bio TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    )
                """)
                db.connection.commit()
            except DataProtectionError as exc:
                db.connection.rollback()
                raise RuntimeError(
                    "Player data key is unavailable or stored profile data cannot be decrypted"
                ) from exc

    def fetch_player(self, player_id):
        row = self.fetch_one("SELECT * FROM players WHERE player_id = ?", (player_id,))
        if row is None:
            return None
        player = dict(row)
        try:
            for field in ("nickname", "avatar", "bio"):
                player[field] = decrypt_text(player[field])
        except DataProtectionError as exc:
            raise self.Error("Stored player data could not be decrypted") from exc
        player.pop("nickname_lookup", None)
        return player

    def insert_player(self, player_id, nickname, avatar, bio, created_at):
        try:
            return self.execute("""
                INSERT INTO players
                (player_id, nickname, nickname_lookup, avatar, bio, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                player_id,
                encrypt_text(nickname),
                lookup_digest("nickname", nickname),
                encrypt_text(avatar),
                encrypt_text(bio),
                created_at,
            ))
        except DataProtectionError as exc:
            raise self.Error("Player data could not be encrypted") from exc

    def update_player(self, player_id, nickname, avatar, bio):
        try:
            return self.execute("""
                UPDATE players
                SET nickname = ?, nickname_lookup = ?, avatar = ?, bio = ?
                WHERE player_id = ?
            """, (
                encrypt_text(nickname),
                lookup_digest("nickname", nickname),
                encrypt_text(avatar),
                encrypt_text(bio),
                player_id,
            ))
        except DataProtectionError as exc:
            raise self.Error("Player data could not be encrypted") from exc
