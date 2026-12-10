"""Field-level encryption for sensitive values persisted by the services."""

import base64
import hashlib
import hmac
import os
from functools import lru_cache
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken


class DataProtectionError(RuntimeError):
    """Raised when protected data cannot safely be read or written."""


@lru_cache(maxsize=4)
def _protection(key_path):
    try:
        key = Path(key_path).read_bytes().strip()
        cipher = Fernet(key)
        raw_key = base64.urlsafe_b64decode(key)
    except (OSError, ValueError, TypeError) as exc:
        raise DataProtectionError(
            f"Unable to load a valid data-encryption key from {key_path}"
        ) from exc

    lookup_key = hmac.new(
        raw_key, b"SubjectsTamer/lookup-index/v1", hashlib.sha256
    ).digest()
    return cipher, lookup_key


def _get_protection():
    key_path = os.environ.get("DATA_ENCRYPTION_KEY_FILE", "/run/secrets/data_key")
    return _protection(key_path)


def validate_data_key():
    _get_protection()


def encrypt_text(value):
    if not isinstance(value, str):
        raise TypeError("Only text values can be encrypted")
    cipher, _ = _get_protection()
    try:
        return cipher.encrypt(value.encode("utf-8")).decode("ascii")
    except UnicodeError as exc:
        raise DataProtectionError("Unable to encode data for encryption") from exc


def decrypt_text(value):
    cipher, _ = _get_protection()
    try:
        return cipher.decrypt(value.encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeError, AttributeError) as exc:
        raise DataProtectionError("Stored data failed authentication or decoding") from exc


def lookup_digest(purpose, value):
    if not isinstance(purpose, str) or not isinstance(value, str):
        raise TypeError("Lookup purpose and value must be text")
    _, lookup_key = _get_protection()
    message = purpose.encode("ascii") + b"\0" + value.encode("utf-8")
    return hmac.new(lookup_key, message, hashlib.sha256).hexdigest()
