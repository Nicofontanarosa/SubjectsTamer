"""Migrazione offline da entrambe le versioni: profilo con hash o credenziali separate.

Usare solo con tutti i servizi arrestati e con un backup coerente dei volumi.
"""

import os
import sqlite3
from contextlib import closing
from pathlib import Path

from authenticator.component.passwords import supported_hash


def columns(db, schema, table):
    return {row[1] for row in db.execute(f"PRAGMA {schema}.table_info({table})")}


def rows(db, schema, table):
    if not columns(db, schema, table):
        return []
    return [dict(row) for row in db.execute(f"SELECT * FROM {schema}.{table}")]


def migrate_credentials():
    player_path = Path(os.getenv("LEGACY_DATA_DIR", "/legacy")) / "players.sqlite"
    auth_path = Path(os.getenv("AUTH_DATA_DIR", "/data")) / "auth.sqlite"
    if not player_path.is_file():
        if auth_path.is_file():
            with closing(sqlite3.connect(auth_path)) as db:
                if columns(db, "main", "credentials") and db.execute("SELECT 1 FROM credentials LIMIT 1").fetchone():
                    raise RuntimeError("Player database missing; restore the corresponding backup")
        print("No player database; fresh installation. Nothing to migrate.")
        return
    auth_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(player_path, timeout=10)) as db:
        db.row_factory = sqlite3.Row
        db.execute("ATTACH DATABASE ? AS auth", (str(auth_path),))
        # SQLite può confermare atomicamente i due file con ATTACH e rollback journal,
        # su filesystem locale. WAL non dà questa garanzia tra file distinti.
        for schema in ("main", "auth"):
            if db.execute(f"PRAGMA {schema}.journal_mode = DELETE").fetchone()[0].lower() != "delete":
                raise RuntimeError("Could not switch journal mode; stop all services")
            db.execute(f"PRAGMA {schema}.synchronous = FULL")
            db.execute(f"PRAGMA {schema}.secure_delete = ON")
        db.execute("PRAGMA foreign_keys = OFF")
        with db:
            db.execute("BEGIN IMMEDIATE")
            pc = columns(db, "main", "players")
            ac = columns(db, "auth", "credentials")
            if not pc or not {"player_id", "nickname", "avatar", "bio", "created_at"} <= pc:
                raise RuntimeError("Unexpected player schema; restore or inspect backup")
            profiles = {r["player_id"]: r for r in rows(db, "main", "players")}
            identities = {r["player_id"]: r for r in rows(db, "auth", "credentials")}
            sessions = rows(db, "auth", "sessions")
            pending = {r["player_id"]: r for r in rows(db, "auth", "pending_registrations")}
            if not set(pending) <= set(identities):
                raise RuntimeError("Orphaned recovery records; inspect backup")
            if "email" not in pc and "email" in ac and not columns(db, "auth", "pending_registrations"):
                if set(profiles) - set(identities) or any(r["account_status"] == "active" and pid not in profiles for pid, r in identities.items()):
                    raise RuntimeError("Inconsistent already-migrated databases; inspect backup")
                if any(not supported_hash(r["password_hash"]) for r in identities.values()):
                    raise RuntimeError("Unsupported credential format")
                if db.execute("PRAGMA auth.foreign_key_check").fetchall():
                    raise RuntimeError("Invalid session references")
                print(f"Already migrated: {len(profiles)} profiles, {len(identities)} identities")
                return
            if "email" not in pc:
                raise RuntimeError("Missing source email; restore a consistent backup")
            for pid, profile in profiles.items():
                if pid not in identities:
                    if "password_hash" not in pc:
                        raise RuntimeError(f"Missing credentials for player {pid}; restore backup")
                    identities[pid] = dict(player_id=pid, password_hash=profile["password_hash"], account_status="active", role="player")
                elif "password_hash" in pc and (identities[pid]["password_hash"] != profile["password_hash"] or identities[pid]["account_status"] != "active"):
                    raise RuntimeError("Conflicting legacy credentials; inspect backup")
            migrated = []
            emails = set()
            for pid, identity in identities.items():
                state = identity["account_status"]
                if state not in ("pending", "active", "deleting", "rolling_back") or not supported_hash(identity["password_hash"]):
                    raise RuntimeError(f"Unsupported identity state or hash for {pid}")
                if state == "active" and pid not in profiles:
                    raise RuntimeError(f"Active account without profile: {pid}")
                candidates = [value.strip().lower() for value in (
                    identity.get("email"), profiles.get(pid, {}).get("email"), pending.get(pid, {}).get("email")
                ) if isinstance(value, str) and value.strip()]
                if len(set(candidates)) > 1:
                    raise RuntimeError(f"Conflicting email for {pid}")
                email = candidates[0] if candidates else None
                if email is None and state != "deleting":
                    raise RuntimeError(f"No recoverable email for {pid}; inspect backup before proceeding")
                if email is not None and email in emails:
                    raise RuntimeError("Duplicate email in source identities")
                if email is not None:
                    emails.add(email)
                migrated.append((pid, email, identity["password_hash"], state, identity["role"]))
            if any(row["player_id"] not in identities for row in sessions):
                raise RuntimeError("Session without credentials; inspect backup")
            db.execute("""CREATE TABLE main.players_new (
                player_id TEXT PRIMARY KEY, nickname TEXT NOT NULL UNIQUE,
                avatar TEXT NOT NULL, bio TEXT NOT NULL, created_at TEXT NOT NULL)""")
            db.executemany("INSERT INTO main.players_new VALUES (?, ?, ?, ?, ?)",
                [(r["player_id"], r["nickname"], r["avatar"], r["bio"], r["created_at"]) for r in profiles.values()])
            db.execute("DROP TABLE IF EXISTS auth.pending_registrations")
            db.execute("DROP TABLE IF EXISTS auth.sessions")
            db.execute("DROP TABLE IF EXISTS auth.credentials")
            db.execute("""CREATE TABLE auth.credentials (
                player_id TEXT PRIMARY KEY, email TEXT UNIQUE, password_hash TEXT NOT NULL,
                account_status TEXT NOT NULL CHECK(account_status IN ('pending','active','rolling_back','deleting')),
                role TEXT NOT NULL DEFAULT 'player', CHECK(email IS NOT NULL OR account_status = 'deleting'))""")
            db.executemany("INSERT INTO auth.credentials VALUES (?, ?, ?, ?, ?)", migrated)
            db.execute("""CREATE TABLE auth.sessions (
                session_id TEXT PRIMARY KEY, player_id TEXT NOT NULL REFERENCES credentials(player_id) ON DELETE CASCADE,
                created_at INTEGER NOT NULL, expires_at INTEGER NOT NULL, revoked_at INTEGER)""")
            db.executemany("INSERT INTO auth.sessions VALUES (?, ?, ?, ?, ?)", [
                (r["session_id"], r["player_id"], r["created_at"], r["expires_at"], r["revoked_at"]) for r in sessions])
            db.execute("CREATE INDEX auth.sessions_player ON sessions(player_id)")
            db.execute("DROP TABLE main.players")
            db.execute("ALTER TABLE main.players_new RENAME TO players")
            if db.execute("PRAGMA auth.foreign_key_check").fetchall():
                raise RuntimeError("Migration foreign key check failed")
        # Il commit precedente ha già concluso la migrazione; VACUUM non è parte del commit.
        for schema in ("main", "auth"):
            db.execute(f"VACUUM {schema}")
        print(f"Migrated {len(profiles)} profiles, {len(identities)} identities, {len(sessions)} sessions. Keep backup protected.")


if __name__ == "__main__":
    migrate_credentials()
