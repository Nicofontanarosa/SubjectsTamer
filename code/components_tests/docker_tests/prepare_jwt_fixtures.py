"""Genera JWT per i soli component test, usando la chiave RSA di secrets-test.
Da eseguire nel container authenticator-component dopo il seed, non in produzione.
"""

import base64
import json
import os
import time

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from authenticator.component import sessions, tokens

if os.getenv("SERVICE_AUTH_TEST_MODE") != "1":
    raise SystemExit("JWT fixtures require component-test mode")

session = sessions.create_session("test-player-123")
if session is None:
    raise SystemExit("Seed account missing or inactive")
valid = session["access_token"]
claims = tokens.decode_token(valid)
if not claims:
    raise SystemExit("Could not verify the control token")
key = tokens.load_key("jwt_private")
now = int(time.time())

def encode(payload, signing_key=key):
    return jwt.encode(payload, signing_key, algorithm="RS256")

expired = encode({**claims, "iat": now - 301, "exp": now - 1})
foreign_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
foreign = encode(claims, foreign_key)
unsigned = jwt.encode(claims, key=None, algorithm="none")
header, payload, signature = valid.split(".")
# Cambia una claim, senza rifirmare il payload.
changed = {**claims, "roles": ["admin"]}
encoded = base64.urlsafe_b64encode(json.dumps(changed, separators=(",", ":")).encode()).rstrip(b"=").decode()
tampered = f"{header}.{encoded}.{signature}"

fixtures = {
    "fixtureValidToken": valid,
    "fixtureExpiredToken": expired,
    "fixtureForeignToken": foreign,
    "fixtureNoneToken": unsigned,
    "fixtureTamperedToken": tampered,
    "fixtureWrongIssuerToken": encode({**claims, "iss": "wrong-issuer"}),
    "fixtureWrongAudienceToken": encode({**claims, "aud": "wrong-audience"}),
}
for name, value in fixtures.items():
    print(f"{name}={value}")
