"""Hashing delle password con scrypt, salt e confronto in tempo costante."""

import hashlib
import hmac
import secrets
import re

from common.secure import is_clean_text

N, R, P = 32768, 8, 1


def _digest(password, salt, n, r, p):
    return hashlib.scrypt(
        password.encode(), salt=salt, n=n, r=r, p=p,
        dklen=64, maxmem=128 * 1024 * 1024,
    ).hex()


def hash_password(password):
    # manteniamo il formato degli hash Werkzeug già salvati nel vecchio database.
    salt = secrets.token_hex(16)
    return f"scrypt:{N}:{R}:{P}${salt}${_digest(password, salt.encode(), N, R, P)}"


# serve per eseguire il calcolo anche se l'utente non esiste.
DUMMY_HASH = hash_password(secrets.token_hex(32))


def valid_password(password):
    if not isinstance(password, str) or not 10 <= len(password) <= 128:
        return False
    if not is_clean_text(password, max_length=128):
        return False
    try:
        password.encode("utf-8")
    except UnicodeError:
        return False
    return True


def supported_hash(stored):
    # controlliamo anche il formato prima di trasferire un hash durante la migrazione.
    if not isinstance(stored, str):
        return False
    try:
        method, salt, expected = stored.split("$")
        return (
            method == f"scrypt:{N}:{R}:{P}"
            and 0 < len(salt) <= 128
            and salt.isascii()
            and re.fullmatch(r"[0-9a-f]{128}", expected) is not None
        )
    except ValueError:
        return False


def verify_password(password, stored):
    # Il limite evita hash costosi su input anomali; le password registrate rispettano già il limite.
    if not is_clean_text(password, max_length=128):
        return False
    try:
        if not supported_hash(stored):
            _digest(password, b"dummy-salt", N, R, P)
            return False
        _, salt, expected = stored.split("$")
        candidate = _digest(password, salt.encode(), N, R, P)
        return hmac.compare_digest(candidate, expected)
    except (ValueError, TypeError, UnicodeError):
        return False
