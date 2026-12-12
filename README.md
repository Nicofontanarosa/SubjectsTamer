# 🎓 Subject Tamer

### 👥 Authors & Acknowledgments

This project was developed as part of an academic project at the [University of Pisa](https://github.com/Unipisa) by the GRASP group, by the following contributors:

* [@diperanto](https://github.com/diperanto) | a.diperna@studenti.unipi.it
* [@riccardo-cristofani](https://github.com/riccardo-cristofani) | r.cristofani@studenti.unipi.it
* [@SaraCroft02](https://github.com/SaraCroft02) | s.boscardin1@studenti.unipi.it
* [@Nicofontanarosa](https://github.com/Nicofontanarosa) | n.fontanarosa@studenti.unipi.it

All team members collaborated on the initial **Design & Planning** phase, including defining **user stories** and designing the system **architecture**.

| Team Member | Covered Microservice(s) | Activities & Responsibilities |
| :--- | :--- | :--- |
| **Nicolò Fontanarosa** | Collector | • Component testing for Collector<br>• Data security (Data in Use, Data in Transit, Data at Rest)<br> |
| **Sara Boscardin** | Encounter, Gateway | • Component testing for Encounter<br>• Integration testing & Performance testing<br>• CI/CD pipelines (GitHub Actions) |
| **Antonio Di Perna** | Player Manager, Authenticator | • Component testing for Player Manager and Authenticator<br>• Access security implementation |
| **Riccardo Cristofani** | Game Manager | • Component testing for Game Manager<br>• Security analysis and security assessment |

#   🚸 A project by the GRASP group

Subject Tamer is a single-player card game inspired by the University of Pisa. Each card represents a university course and is illustrated with artwork. The browser client is written in plain JavaScript, while game logic and player progress are handled by backend services.

## API Documentation

Browse the endpoints for Authenticator, Collector, Encounter, Game Manager, Gateway, and Player Manager in the [interactive API documentation](https://nicofontanarosa.github.io/SubjectsTamer/), or view their OpenAPI specifications directly in [`docs/openapi`](docs/openapi).

## Repository file list

Browse [the repository file index](docs/FILE_INDEX.md) for a structured overview of tracked files, grouped by directory and purpose, with a brief explanation of each group. It covers source code, configuration, tests, and documentation; generated secrets and other Git-ignored local files are excluded.

# 🤸 Quickstart

For the first setup only, open a terminal in the `code/` directory and create the local certificates:

```sh
./scripts/make-secrets.sh
```

`make-secrets.sh` creates self-signed certificates and Fernet data-encryption keys in two separate bundles: `secrets/` for the application and `secrets-test/` for component tests (including their stubs). It reuses existing certificates and keys; set `REGENERATE_TLS_CERTS=1` only when you intentionally want to replace certificates. Keep both directories out of version control.

For each backend start, run:

```sh
export SECRETS_GID="$(id -g)"
docker compose up --build
```

`SECRETS_GID` lets the non-root containers read their mounted private keys through a restricted supplementary group; do not start the services as root.

Wait until the services report that they are healthy. The last service you have to see is gateway-1. Before opening the frontend, visit [https://localhost:5000/health](https://localhost:5000/health) in your browser and manually accept the self-signed **gateway** certificate for local development. The page should show the gateway health response. Keep the backend terminal running.

Open a second terminal in the same `code/` directory, set the same group ID, and start the standalone frontend container with Docker:

```sh
export SECRETS_GID="$(id -g)"
docker build -f frontend/Dockerfile -t monster-tamer-frontend .
docker run --rm --group-add "$SECRETS_GID" \
  -p 127.0.0.1:8000:8443 \
  -v "$PWD/secrets/frontend.crt:/run/secrets/cert:ro" \
  -v "$PWD/secrets/frontend.key:/run/secrets/key:ro" \
  monster-tamer-frontend
```

Now open [https://localhost:8000](https://localhost:8000). Since the frontend uses its own self-signed certificate, manually accept the **frontend** certificate as well. After accepting both certificates—in this order—register a tamer and begin exploring. The frontend connects only to the API Gateway; it never calls an internal service or a database. The frontend container remains separate from Compose and is not attached to the backend network.

The browser approvals are per certificate: approving the frontend does not approve the gateway, or vice versa. If you intentionally regenerate the certificates with `REGENERATE_TLS_CERTS=1`, repeat the approvals for the new certificates.

To check the API certificate from a terminal, run `curl --cacert secrets/ca-bundle.pem https://localhost:5000/health`. A client without the bundle should reject the self-signed certificate.

To stop the frontend, press `Ctrl+C` in its terminal. To stop the backend services, press `Ctrl+C` in the Compose terminal, then run:

```sh
SECRETS_GID="$(id -g)" docker compose down
```

This stops the services but preserves player accounts, collections, and history. To permanently delete that data as well, run `docker compose down --volumes` instead.

-----------

Player Manager, Collector, Encounter, and Game Manager each own an isolated SQLite database. Game Manager keeps only in-progress battles in process memory; inactivity for 30 minutes or a Game Manager restart discards that temporary state without recording a loss. Explicit abandonment is saved as a loss. Completed battle propagation state is stored in Game Manager's `game_manager.sqlite`; an in-process recovery worker retries unfinished Collector/Encounter updates, and another battle for that player is blocked until synchronization finishes or the result is permanently cancelled.

Game Manager logs at `LOG_LEVEL` (default `INFO`) using timestamp, severity, logger, event name, and structured `key=value` diagnostic fields. Propagation and retry diagnostics include battle/player IDs, service, endpoint, HTTP method, response status or network/timeout category, attempt, payload, response body, and detail. Permanent 4xx responses are logged at `ERROR` and are not retried; each compensating DELETE result is logged separately. The OpenAPI contracts define item-scoped compensation operations—remove one Collector card or one Encounter by player and battle ID—which must return 204 when the item is already absent as well as when removed. Game Manager only marks compensation successful after a successful DELETE response; transient DELETE failures remain pending and keep the player blocked, while permanent compensation failures are recorded and reported without claiming success.

## DA FARE
One certificate **per service**. All certificates are in `ca-bundle.pem`


-------------
# Test inventory

The inventories below summarize the Bruno component and end-to-end test cases currently defined in the repository. They follow the suites' numbered order and include setup and stub-verification requests where those are part of the suite. They describe defined tests, not evidence that a particular run passed.

| Scope | Detailed inventory |
|---|---|
| Authenticator | [Component test inventory](docs/tests/authenticator.md) |
| Collector | [Component test inventory](docs/tests/collector.md) |
| Encounter | [Component test inventory](docs/tests/encounter.md) |
| Game Manager | [Component test inventory](docs/tests/game-manager.md) |
| Player Manager | [Component test inventory](docs/tests/player-manager.md) |
| API Gateway | Gateway checks are included in the [integration test inventory](docs/tests/integration.md); there is no separate Gateway component collection. |
| Integration (all services) | [End-to-end test inventory](docs/tests/integration.md) |

These pages are intended as a maintainable reference: add a case to its inventory when adding it to the corresponding Bruno collection, keeping the collection order. The inventories also note differences between the supplied test documents and the current repository definitions.

# 🧪 Component tests with Bruno

The Bruno collection in `tests/component_tests/` contains component tests for Authenticator, Collector, Encounter, Player Manager, and Game Manager. Its `components-environment` environment points to the isolated test services on ports 5006–5011; it does not use the application stack in `docker-compose.yml`.

Requirements: Docker with the Compose plugin and the Bruno CLI. If the CLI is not installed, install it once with:

```sh
npm install --global @usebruno/cli
```

From the `code/` directory, start all five test stacks:

```sh
if [ ! -f secrets-test/ca-bundle.pem ]; then ./scripts/make-secrets.sh; fi
export SECRETS_GID="$(id -g)"
docker compose -p collector-tests -f tests/docker_tests/compose.collector.yaml up --build -d --wait &&
docker compose -p encounter-tests -f tests/docker_tests/compose.encounter.yaml up --build -d --wait &&
docker compose -p player-manager-tests -f tests/docker_tests/compose.player_manager.yaml up --build -d --wait &&
docker compose -p game-manager-tests -f tests/docker_tests/compose.game_manager.yaml up --build -d --wait &&
docker compose -p authenticator-tests -f tests/docker_tests/compose.authenticator.yaml up --build -d --wait
```

DEVELOPER MODE

If startup fails with `500 Internal Server Error` referencing `~/.docker/desktop/docker.sock` or `buildx_buildkit_default`, the selected Docker Desktop engine/BuildKit is unavailable; this is not a Compose-file error. Check `docker context ls` and `docker version`. If the `default` context points to a running Docker Engine, switch to it and rerun the commands:


togleire questo errore e mettere guida con foto di uso bruno per test

```sh
docker context use default
docker version
```

Then run the full Bruno collection over HTTPS from the collection root:

```sh
cd "tests/component_tests"
bru run --env components-environments --cacert ../../secrets-test/ca-bundle.pem
```

The same collection can be opened in the Bruno desktop app; select the `components-environments` environment, add `secrets-test/ca-bundle.pem` as a trusted CA in Bruno's settings, and run the collection. After testing, stop the stacks and remove their isolated test databases (the seed containers will recreate them next time):

```sh
export SECRETS_GID="$(id -g)"
docker compose -p collector-tests -f tests/docker_tests/compose.collector.yaml down -v
docker compose -p encounter-tests -f tests/docker_tests/compose.encounter.yaml down -v
docker compose -p player-manager-tests -f tests/docker_tests/compose.player_manager.yaml down -v
docker compose -p game-manager-tests -f tests/docker_tests/compose.game_manager.yaml down -v
docker compose -p authenticator-tests -f tests/docker_tests/compose.authenticator.yaml down -v
```

# 🧩 Deterministic integration battle test

The Bruno integration test for a boss victory uses the real Game Manager, Collector, Encounter, and application databases. To make the victory repeatable, only the Game Manager loads a test catalog containing one low-stat boss; Collector and Encounter continue using the normal catalog and databases.

For Bruno Desktop, open the `tests/integration_tests` collection and select the `integration-environment` environment. Its service URLs go through the local gateway at `https://localhost:5000`, whose certificate is signed by the project-local development CA. Since the certificates are generated locally and are not included in the repository, first generate them as described in Quickstart. Then, in Bruno, open **Preferences → General**, enable **Use Custom CA Certificate**, and select `secrets/ca-bundle.pem`. Do not select `secrets-test/ca-bundle.pem`; that bundle is for the isolated component-test services. See Bruno's [custom CA certificate instructions](https://docs.usebruno.com/auth/add-and-manage-certs).

After starting the normal application stack, enable this fixture before running the Bruno `Integration/04_Battle` folder. The override must remain active through `Integration/05_Cross-service_Verification` and `Integration/06_Cleanup`; those assertions depend on the deterministic `english-qualification` boss. If Test 20 returns a different boss, stop the run and activate the override rather than changing the assertions.

```sh
export SECRETS_GID="$(id -g)"
docker compose -f docker-compose.yml -f tests/docker_tests/docker-compose.integration-battle.yml up -d --build --force-recreate game-manager
```

 Run the integration folders in order so Bruno's runtime variables are available. After the integration run and cleanup, restore the normal Game Manager catalog:

```sh
docker compose -f docker-compose.yml up -d --build --force-recreate game-manager
```

Do not use the battle fixture for normal gameplay.

## 📈 Load tests with Locust

Run these commands from `code/`. First complete the certificate setup and start the application stack as described above; `secrets/ca-bundle.pem` is used to verify the local Gateway certificate. Install Locust once with `python -m pip install locust`.

For load tests, start or recreate the Gateway with the dedicated override `gateway_carico.yml`. This override raises only the registration and login limits to 200 and 300 attempts per 60-second SQLite window respectively, leaving ports, certificates, volumes and network configuration unchanged:

```sh
export SECRETS_GID="$(id -g)"
docker compose -f docker-compose.yml -f gateway_carico.yml up -d --build --force-recreate gateway
```

The higher limits make room for account creation and concurrent virtual-user login; `REGISTRATION_RATE_LIMIT=200` and `LOGIN_RATE_LIMIT=300` apply within the Gateway's fixed `RATE_WINDOW=60`-second SQLite window (`/tmp/gateway-rate-limit.sqlite`) and do not alter the normal application defaults. At the end of the tests, or whenever load-test limits are no longer needed, recreate the Gateway with the base Compose file only:

```sh
docker compose -f docker-compose.yml up -d --build --force-recreate gateway
```

Create 120 accounts through the public Gateway. The script prompts for a password (at least 10 characters); alternatively, set `LOADTEST_PASSWORD` in the environment. The local credentials file is ignored by Git because it contains passwords:

```sh
python3 manage_loadtest_users.py --ca-bundle secrets/ca-bundle.pem create --count 120
```

Run each load profile separately from the same directory. Each test lasts about 30 seconds, starts at 5 users per second, and uses a distinct account for each virtual user:

```sh
locust -f locustfile.py --headless --users 10 --spawn-rate 5 --run-time 30s
locust -f locustfile.py --headless --users 50 --spawn-rate 5 --run-time 30s
locust -f locustfile.py --headless --users 100 --spawn-rate 5 --run-time 30s
```

The Locust tasks exercise the five Hall requests: profile, collection, catalog, encounter history, and tutorial. Login is performed once in `on_start()`, which extracts `access_token` from `POST /auth/login` and sends `Authorization: Bearer <token>` on the authenticated Hall requests. The script uses the locally generated CA bundle by default and lets request/response validation failures affect Locust metrics.

After all runs, delete the test accounts and their associated game data. Cleanup logs in with each saved email/password, obtains a fresh access token, and sends `Authorization: Bearer <token>` with `DELETE /players/{playerId}`:

```sh
python3 manage_loadtest_users.py --ca-bundle secrets/ca-bundle.pem cleanup
```

If cleanup reports failures, the remaining accounts stay in `loadtest_users.json` so the command can be retried. The account manager accepts `--base-url`, `--ca-bundle`, and `--users-file` options; the Locust file accepts the corresponding `LOADTEST_BASE_URL`, `LOADTEST_CA_BUNDLE`, and `LOADTEST_USERS_FILE` environment variables.

Player Manager, Collector, and Encounter each own a persistent SQLite database. Active battle state is held in Game Manager memory and is discarded after 30 minutes of inactivity or when Game Manager restarts. Completed history and rewards are saved before a battle is reported complete.

# ⚙️ How does it work?

For detailed architectural and functional specifications, please refer to the `doc/` directory. The OpenAPI specification files for the microservices are located in the `docs/openapi/` directory and can be viewed via Swagger UI.

## Game loop

1. Register with an email, password, and tamer name. Three distinct random 6/9-CFU cards are bound to your first team.
2. Inspect your collection and the complete playable codex; edit and save a three-card team.
3. Start an encounter. Game Manager selects an unowned subject with CFU-weighted odds, raises its HP/Attack/Defense by 150% (2.5x total), and tosses initiative.
4. Choose a living companion to strike. The boss answers against a random living companion. A victory awards the normal, unboosted subject; a defeat awards nothing.
5. View your chronicle and graduation progress. The entire team heals after every concluded encounter; there are no stamina limits.

Department advantages form a wheel: 

- Computer Science > Engineering > Medicine and Surgery > Law > Computer Science.

An advantaged strike gains 20% Attack and the defender receives 20% less Defense. HP, Attack, and Defense start from catalog values or scale with CFU, then each receives an independent, stable pseudo-random **reduction of 0-10 points per card**. The reduction is derived from the card ID, so a card's stats match across services and do not change between requests. The battle engine scales player and boss strike power separately to keep encounters playable while retaining the stat buff and department modifiers.

### Image-backed catalog

Only subjects with matching artwork in `shared/assets/` are enabled: 15 Computer Science courses, 14 Engineering courses, 16 Medicine and Surgery courses, and 18 Law courses (63 in total). Their catalog records, department, CFU, derived rarity/stats, and artwork paths are in `shared/catalog.json`; the corresponding card images are served by the Collector. New subjects are not added unless matching project artwork is provided.

### Project structure

```text
code/
├── collector/            Persistent owned-card collection and team validation
├── common/               Shared catalog and SQLite helpers
├── encounter/            Persistent encounter history
├── frontend/             Responsive fantasy UI and image assets
├── game_manager/         In-memory turn-based battle lifecycle and rewards
├── gateway/              The only host-published REST entry point
├── player_manager/       Registration, password login, profiles, and tutorial
├── shared/               Image-backed catalog, tutorial, and card artwork
├── docs/openapi/         Public and service REST API contracts
└── docker-compose.yml    Backend deployment
```

## Services and REST API

| Service | Responsibility | Main endpoints |
|---|---|---|
| API Gateway | HTTPS route dispatch | `GET /health`, all public routes below |
| Player Manager | Account creation/login, profile, deletion coordination, tutorial | `POST /players`, `POST /auth/login`, `POST /auth/logout`, `GET/PUT/DELETE /players/{playerId}`, `GET /tutorial` |
| Collector | Collection, image delivery, exact-three team validation | `GET /monsters`, `GET /players/{playerId}/collection`, `GET /monsters/{monsterId}/image`, `PUT /players/{playerId}/team` |
| Game Manager | Boss selection, initiative, turn processing, outcomes, reward orchestration | `POST /battles`, `POST /battles/{battleId}/actions` |
| Encounter | Idempotent result persistence and player history | `GET /players/{playerId}/encounters` |

Service-to-service endpoints are documented separately under `docs/openapi/`. The gateway does not forward `/internal/` paths, and no internal service port is published. There are no bearer-token or internal-token headers.

# API calls on startup and login

When the frontend opens with no player profile saved in the browser, it displays the login page without making an API request. Submitting the login form sends `POST /auth/login` with the email and password to the API Gateway over HTTPS; because the request uses JSON from a different origin, the browser first sends an `OPTIONS /auth/login` CORS preflight. The Gateway forwards the `POST` to Player Manager over HTTPS. A successful response contains the player profile, which the frontend saves in `localStorage`.

The frontend then loads the data needed by the game with five `GET` requests in parallel through the Gateway:

| Request | Service |
|---|---|
| `GET /players/{playerId}` | Player Manager |
| `GET /players/{playerId}/collection` | Collector |
| `GET /monsters?playerId={playerId}` | Collector |
| `GET /players/{playerId}/encounters?limit=100` | Encounter |
| `GET /tutorial` | Player Manager |

Once these requests succeed, the frontend renders the Hall; rendering that page does not trigger additional API calls. The current Hall has no card images. If a profile is already saved in `localStorage` when the frontend opens, it skips the login page and loads the same five resources directly.

### Collection progress and image cache

The Collector responses include progress counts, but the frontend calculates the “Road to graduation” display from the loaded lists: `state.collection.length` is the number owned, `state.catalog.length` is the catalog total, and the percentage is `Math.round(owned / total * 100)`. For example, 8 owned cards out of 63 gives `8 / 63` and `13%`.

Card artwork is fetched from `GET /monsters/{monsterId}/image`. In the frontend, `imageCache` keeps a promise for each card's downloaded image blob and its generated object URL, keyed by monster ID. This reuses the same download when an image is requested again during that page session and avoids duplicate concurrent requests. If a download fails, its cache entry is removed so a later render can retry. Object URLs are revoked and the map cleared on logout; URLs are also revoked when the page is left. The Collector marks image responses as conditionally cacheable for one hour, but the frontend's shared `fetch` helper sets `cache: "no-store"` on API requests, so browser HTTP caching is not relied on by these calls.

## Point 2 — Data in use

The Gateway and all five backend services apply the shared request hardening in `code/common/secure.py` at their Flask boundaries. Request bodies and form data are limited to 10,000 bytes; multipart requests are limited to 32 parts. The request target is limited to 8,192 bytes, each path segment to 128 printable characters, and the query string to 64 parameter names.

JSON parsing rejects `NaN`/`Infinity`, non-finite floats, integers outside the signed 64-bit range, duplicate object keys, nesting deeper than 64 levels, and strings that are non-printable or longer than 1,000 characters. JSON responses also refuse non-finite numbers. Password-token form requests reject duplicate fields.

Services apply additional validation where data is used: new passwords must be printable and 10–128 characters; player nicknames are limited to 32 characters, avatars to 40, and biographies to 500; encounter IDs, teams, results, timestamps, turn counts, and pagination are checked against their endpoint rules. Malformed input is rejected rather than silently replaced with a usable value.

## Point 3 — Data at rest

Sensitive player fields are encrypted individually with Fernet before being written to SQLite and decrypted when needed by the service. The Authenticator encrypts email addresses and salted scrypt password hashes; the Player Manager encrypts nicknames, avatars, and biographies. The password itself is never stored. Keyed HMAC indexes support email lookup and nickname uniqueness without keeping those values in cleartext. This is field-level encryption, not encryption of the entire SQLite file; fields that do not need confidentiality remain ordinary database values.

`./scripts/make-secrets.sh` generates independent `auth_data_key` and `player_data_key` Fernet keys for both `secrets/` and `secrets-test/`, using the OpenSSL URL-safe Base64 format (`openssl rand -base64 32 | tr '+/' '-_'`). The keys have owner/group read permissions and are mounted into the relevant containers as runtime secrets. They are excluded from Git and from Docker build contexts. Keep the keys private and backed up separately from the SQLite volumes: replacing or losing a key makes its encrypted fields unreadable. The database schema is initialized directly in its encrypted form; the application does not convert an older database format at startup.

# 🙌 DISCLAIMER

While We do our best to detect code anomalies, We cannot guarantee that this software is error-free. Please ensure that you respect users' privacy and have proper authorization to use it. Additionally, while preparing our documentation, we apologize if any information regarding services or implementation choices is missing or incomplete.