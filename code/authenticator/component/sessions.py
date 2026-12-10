"""Creazione, verifica e revoca delle sessioni."""

import time
import uuid

from . import tokens
from .storage import database


def create_session(player_id):
    now = int(time.time())
    session_id = str(uuid.uuid4())
    with database() as db:
        # il lock impedisce che l'account cambi stato mentre creiamo la sessione.
        db.execute("BEGIN IMMEDIATE")
        row = db.fetch_one(
            "SELECT role FROM credentials WHERE player_id = ? AND account_status = 'active'",
            (player_id,),
        )
        if row is None:
            return None
        token = tokens.issue_token(player_id, session_id, now, row["role"])
        db.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
        db.execute(
            "INSERT INTO sessions VALUES (?, ?, ?, ?, NULL)",
            (session_id, player_id, now, now + tokens.TTL),
        )
    return {"access_token": token, "token_type": "Bearer", "expires_in": tokens.TTL}


def inspect_session(token, *, allow_deleting=False):
    # prima controlliamo la firma e le claims; poi lo stato effettivo nel database.
    claims = tokens.decode_token(token)
    if not claims:
        return None
    with database() as db:
        row = db.fetch_one(
            """SELECT c.role, c.account_status, c.email_ciphertext
               FROM sessions s JOIN credentials c USING(player_id)
               WHERE s.session_id = ? AND s.player_id = ? AND s.revoked_at IS NULL
               AND s.expires_at > ?""",
            (claims["sid"], claims["sub"], int(time.time())),
        )
        email = db.decrypt_email(row["email_ciphertext"]) if row and row["email_ciphertext"] else None
    if row is None or (row["account_status"] != "active" and not (allow_deleting and row["account_status"] == "deleting")):
        return None
    return {"active": True, "sub": claims["sub"], "sid": claims["sid"], "roles": [row["role"]], "email": email}


def revoke_session(token):
    claims = tokens.decode_token(token)
    if claims:
        with database() as db:
            db.execute(
                """UPDATE sessions SET revoked_at = ?
                   WHERE session_id = ? AND player_id = ? AND revoked_at IS NULL""",
                (int(time.time()), claims["sid"], claims["sub"]),
            )
