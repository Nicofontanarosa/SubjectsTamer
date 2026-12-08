"""Credenziali e stati dell'identità; nessuna chiamata ai servizi applicativi."""

import re
import uuid

from . import sessions
from .exceptions import AuthenticationError, ConflictError, NotFoundError, ValidationError
from .passwords import DUMMY_HASH, hash_password, valid_password, verify_password
from .storage import database


def invalid_credentials():
    return AuthenticationError("invalid_credentials", "Email or password is incorrect")


def normalize_email(email):
    if not isinstance(email, str):
        raise ValidationError("invalid_email", "Enter a valid email address")
    email = email.strip().lower()
    try:
        email.encode("utf-8")
    except UnicodeError as exc:
        raise ValidationError("invalid_email", "Enter a valid email address") from exc
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValidationError("invalid_email", "Enter a valid email address")
    return email


def reserve_account(body):
    email = normalize_email(body.get("email"))
    password = body.get("password")
    if not valid_password(password):
        raise ValidationError("weak_password", "Password must contain 10 to 128 characters")
    # calcoliamo l'hash fuori dalla transazione; il vincolo UNIQUE protegge anche i worker concorrenti.
    password_hash = hash_password(password)
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.fetch_one("SELECT * FROM credentials WHERE email = ?", (email,))
        if row is None:
            player_id = str(uuid.uuid4())
            db.execute("""INSERT INTO credentials (player_id, email, password_hash, account_status, role)
                          VALUES (?, ?, ?, 'pending', 'player')""", (player_id, email, password_hash))
            return {"playerId": player_id, "email": email}, True
    # il retry non può prendere possesso di una prenotazione creata da un altro utente.
    if row["account_status"] in ("pending", "rolling_back") and verify_password(password, row["password_hash"]):
        return {"playerId": row["player_id"], "email": email}, False
    raise ConflictError("account_exists", "Email is already in use or registration is unavailable")


def account_state(player_id):
    with database() as db:
        row = db.fetch_one("SELECT account_status FROM credentials WHERE player_id = ?", (player_id,))
    if row is None:
        raise NotFoundError("not_found", "Account not found")
    return row["account_status"]


def transition(player_id, previous, following):
    # ogni transizione è condizionale; ripetere una transizione già confermata è innocuo.
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.fetch_one("SELECT account_status FROM credentials WHERE player_id = ?", (player_id,))
        if row is None:
            raise NotFoundError("not_found", "Account not found")
        if row["account_status"] == following:
            return
        if row["account_status"] != previous:
            raise ConflictError("account_state", "Account is not in the required state")
        db.execute("UPDATE credentials SET account_status = ? WHERE player_id = ?", (following, player_id))


def remove_account(player_id):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.fetch_one("SELECT account_status FROM credentials WHERE player_id = ?", (player_id,))
        if row is None:
            return
        if row["account_status"] not in ("deleting", "rolling_back"):
            raise ConflictError("account_state", "Account cannot be removed in its current state")
        db.execute("DELETE FROM credentials WHERE player_id = ?", (player_id,))


def login(body):
    password = body.get("password")
    try:
        email = normalize_email(body.get("email"))
        if not isinstance(password, str):
            raise ValueError()
        password.encode("utf-8")
    except (ValidationError, ValueError, UnicodeError):
        verify_password("", DUMMY_HASH)
        raise invalid_credentials()
    with database() as db:
        row = db.fetch_one("SELECT * FROM credentials WHERE email = ?", (email,))
    password_ok = verify_password(password, row["password_hash"] if row else DUMMY_HASH)
    if not row or not password_ok or row["account_status"] != "active":
        raise invalid_credentials()
    result = sessions.create_session(row["player_id"])
    if result is None:
        raise invalid_credentials()
    return {**result, "playerId": row["player_id"], "email": row["email"]}
