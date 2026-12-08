"""Generazione e verifica dei JWT firmati con RS256."""

import logging
import os
from pathlib import Path

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from .exceptions import StorageError

logger = logging.getLogger(__name__)

ISSUER = "monster-tamer-authenticator"
AUDIENCE = "monster-tamer-api"
TTL = 300


def read_key(name):
    # le chiavi vengono montate come secrets, non sono salvate nel codice.
    try:
        return Path(os.getenv(name.upper(), "/run/secrets/" + name)).read_bytes()
    except OSError as exc:
        logger.exception("Could not read JWT key")
        raise StorageError("storage_error", "The session service is unavailable") from exc


def load_key(name):
    # distinguiamo un errore delle chiavi locali da un JWT presentato dal client non valido.
    data = read_key(name)
    try:
        if name == "jwt_private":
            key = serialization.load_pem_private_key(data, password=None)
            if not isinstance(key, rsa.RSAPrivateKey):
                raise ValueError("RSA private key required")
        else:
            key = serialization.load_pem_public_key(data)
            if not isinstance(key, rsa.RSAPublicKey):
                raise ValueError("RSA public key required")
        if key.key_size < 2048:
            raise ValueError("RSA key must contain at least 2048 bits")
        return key
    except (ValueError, TypeError) as exc:
        logger.exception("Invalid JWT key")
        raise StorageError("storage_error", "The session service is unavailable") from exc


def issue_token(player_id, session_id, now, role):
    claims = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": player_id,
        "sid": session_id,
        "iat": now,
        "exp": now + TTL,
        "roles": [role],
    }
    try:
        return jwt.encode(claims, load_key("jwt_private"), algorithm="RS256")
    except (jwt.InvalidKeyError, ValueError, TypeError) as exc:
        logger.exception("Invalid JWT signing key")
        raise StorageError("storage_error", "The session service is unavailable") from exc


def decode_token(token):
    # l'algoritmo è scelto dal servizio, non dall'header del token ricevuto.
    try:
        claims = jwt.decode(
            token,
            load_key("jwt_public"),
            algorithms=["RS256"],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={"require": ["iss", "aud", "sub", "sid", "iat", "exp", "roles"]},
        )
        if (
            not isinstance(claims["sub"], str) or not claims["sub"]
            or not isinstance(claims["sid"], str) or not claims["sid"]
            or type(claims["iat"]) is not int or type(claims["exp"]) is not int
            or claims["exp"] <= claims["iat"]
            or not isinstance(claims["roles"], list) or not claims["roles"]
            or any(not isinstance(role, str) or not role for role in claims["roles"])
        ):
            return None
        return claims
    except jwt.InvalidKeyError as exc:
        logger.exception("Invalid JWT verification key")
        raise StorageError("storage_error", "The session service is unavailable") from exc
    except (jwt.InvalidTokenError, ValueError, TypeError, OverflowError):
        return None
