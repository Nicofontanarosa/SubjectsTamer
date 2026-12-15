# Security and Operability Review

## Scope

Reviewed the repository as delivered, including all source directories, Docker
configuration, setup documentation, OpenAPI files, final report, backlog, and
test documentation. Validation included:

- Docker Compose configuration and startup of the complete application stack
- HTTPS health and root endpoints
- Account registration, login, collection, catalog, battle, abandonment,
  encounter history, and deletion
- Cross-player authorization rejection
- Frontend container build and HTTPS serving
- Game Manager unit tests
- Static security review of TLS, JWTs, service credentials, authorization,
  account lifecycle, and request hardening

## Security findings

| Severity | Location | Finding | Confidence |
|---|---|---|---|
| MEDIUM | `code/*/Dockerfile` | Internal HTTPS is server-authenticated TLS, not mutual TLS. Gunicorn is started with `--certfile` and `--keyfile`, but no `--ca-certs` or `--cert-reqs` client-certificate configuration is present. A caller that knows a valid service credential can establish a connection without presenting a client certificate. | 9/10 |

## Concrete operability and documentation findings

1. **Integration-test Desktop instructions use the wrong CA bundle.**  
   [README.md](/README.md) directs Bruno Desktop integration users to configure
   `secrets-test/ca-bundle.pem`, while the integration suite runs against the
   normal application stack on `https://localhost:5000`, whose certificate is
   created in `secrets/` and should be verified with
   `secrets/ca-bundle.pem`. The CLI command already uses the correct
   `../../secrets/ca-bundle.pem` bundle. This mismatch can make the documented
   Bruno Desktop setup fail even though the CLI setup is valid.

2. **The standalone Game Manager unit test is not reproducible by default.**  
   `game_manager/app.py` initializes a SQLite database during module import.
   When `DATA_DIR` is unset, local `pytest` collection tries to use
   `/data/game_manager.sqlite` and fails with `PermissionError`. The tests pass
   with `DATA_DIR=/tmp/subject-tamer-gm-test`. The README documents Bruno and
   Locust suites but does not document this pytest command or required
   `DATA_DIR` value.

3. **The final report's "limited" and "gap" acknowledgements are honest, not
   hidden defects.**  
   The report identifies missing audit logging, static-content integrity
   checking, repository branch protection, distributed brute-force protection,
   general public flood limits, storage growth limits, and direct database
   integrity tests as residual risks or gaps. These omissions should be
   preserved in the oral presentation rather than described as fully mitigated.

## Verified working behavior

- Docker Compose configuration resolves correctly with `SECRETS_GID`.
- All six backend containers became healthy.
- The Gateway health and root endpoints responded over HTTPS.
- Registration created 3 starter cards and returned a session.
- Login, collection, 63-card catalog, battle creation, abandonment, encounter
  history, and account deletion worked.
- A cross-player collection request was rejected with HTTP 403.
- The standalone frontend built and served its index over HTTPS.
- Game Manager unit tests passed: 24 tests.
- Catalog verification found the expected 63 catalog entries.
- A deleted account could no longer log in.

## Residual security notes

The repository has useful compensating controls: dedicated per-caller service
secrets, caller/path/method allowlists, JWT signature and claim verification,
session revocation and expiration, field-level encryption, request-size
hardening, and per-IP login/registration limits. These controls reduce risk but
do not turn internal server-authenticated HTTPS into mutual TLS.
