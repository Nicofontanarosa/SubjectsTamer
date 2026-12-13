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

Subject Tamer is a single-player card game inspired by the University of Pisa. Each card represents a [university course](docs/game-subject.md) and is illustrated with artwork. The browser client is written in plain JavaScript, while game logic and player progress are handled by backend services.

# 🎲 Product Overview

**Monster Tamer** serves as the backend system for a game where users, known as **Tamers**, manage a persistent collection of monsters, represented in this setting as **university subjects**. 
Through the platform, Tamers can:
* **Build Custom Teams:** Assemble strategic lineups from their personal collection to take on various in-game encounters.
* **Complete Encounters:** Resolve combat outcomes and earn opportunities to unlock **stronger and rarer subjects**.
* **Review History:** Access and inspect detailed historical records of all previously completed encounters.
* **Tuturial Tab**: Read a brief overview of the game alongside the core gameplay rules outlined above.

The ultimate goal of the game is to graduate by battling, defeating, and acquiring all available university subjects.

![Subject Tamer game loop](docs/img/gameloop.png)

## ❍ Game Loop

1. **Register & Claim Your Starter Team:** Sign up using an email address, password, and Tamer name. To kick off your journey, **three distinct random 6- or 9-CFU cards** are automatically bound to your starting team.
2. **Manage Collection, Codex & Lineup:** Browse your owned subjects alongside the full playable codex to see what is available. You can customize, edit, and save a **three-card active team** tailored to upcoming challenges.
3. **Initiate an Encounter:** Launch a battle against an opponent selected by the **Game Manager**. It picks an unowned subject using **CFU-weighted odds**, boosts its **HP, Attack, and Defense by 150% (2.5x total)**, and flips for initiative to determine turn order.
4. **Execute Combat & Claim Rewards:** Pick one of your active, living companions to attack. The boss then retaliates against a randomly chosen living companion on your team:
   * **Victory:** You unlock the normal, unboosted version of the defeated subject, and never encounter or fight a boss/subject that is already part of your collection anymore.
   * **Defeat:** You walk away with no new subject reward.
5. **Track Progress & Recover:** Check your encounter chronicle and monitor your overall graduation progress. Your whole team is **automatically healed after every finished encounter**, and there are **no stamina limits** restricting how often you play.

### Combat Rules & Department Wheel

Departmental matchups follow a cyclical advantage wheel:

* **Computer Science** beats **Engineering**
* **Engineering** beats **Medicine and Surgery**
* **Medicine and Surgery** beats **Law**
* **Law** beats **Computer Science**

When a striker has a department advantage:
* The attacker gains **+20% Attack**.
* The defender suffers a **-20% Defense** reduction.

**Stat Scaling & Variance:** Base **HP, Attack, and Defense** come from catalog values or scale according to **CFU**. Afterward, each stat receives an independent, stable pseudo-random **reduction of 0–10 points per card**.

## 🐞 API Documentation

Browse the endpoints for Authenticator, Collector, Encounter, Game Manager, Gateway, and Player Manager in the [interactive API documentation](https://nicofontanarosa.github.io/SubjectsTamer/), or view their OpenAPI specifications directly in [`docs/openapi`](docs/openapi).

On each page load, the frontend clears its legacy authentication keys from `localStorage` and displays the sign-in screen; it does not restore a saved profile or session. The current profile and access token stay in JavaScript memory, so reloading the page requires signing in again. Sign-in sends `POST /auth/login` to the API Gateway over HTTPS, while account creation sends `POST /players`. Both requests use JSON and, because the frontend and Gateway are different origins, require a CORS `OPTIONS` preflight; the browser can reuse a cached preflight result. 

After successful sign-in or registration, the frontend loads the game data with five authenticated `GET` requests in parallel through the Gateway:

| Request | Service |
|---|---|
| `GET /players/{playerId}` | Player Manager |
| `GET /players/{playerId}/collection` | Collector |
| `GET /monsters?playerId={playerId}` | Collector |
| `GET /players/{playerId}/encounters?limit=100` | Encounter |
| `GET /tutorial` | Player Manager |

Once these requests succeed, the frontend renders the Hall. Rendering the Hall makes no additional API calls, and the Hall itself displays no card images; other views load artwork when their cards are rendered. Since the five requests include an `Authorization` header, the browser may also send CORS preflights for them.

### Collection progress and image cache

The collection response includes progress counts, but the Collection view calculates the “Road to graduation” display from the loaded lists: `state.collection.length` is the number owned, `state.catalog.length` is the catalog total, and the percentage is `Math.round(owned / total * 100)`. For example, 8 owned cards out of 63 gives `8 / 63` and `13%`.

Card artwork is fetched from `GET /monsters/{monsterId}/image`. The frontend's `imageCache`, keyed by monster ID, keeps a promise for the object URL created from each downloaded image blob. This reuses the same download during the session and prevents duplicate concurrent requests. If a download fails, its cache entry is removed so a later render can retry. On logout, the frontend revokes the object URLs and clears the cache; it also revokes the URLs when the page is left. Collector's image endpoint allows conditional responses with a one-hour cache lifetime, but the Gateway sets `Cache-Control: no-store` and the frontend's shared `fetch` helper uses `cache: "no-store"`, so browser HTTP caching is not used by the app.

## Repository file list

Browse [the repository file index](docs/FILE_INDEX.md) for a structured overview of tracked files, grouped by directory and purpose, with a brief explanation of each group. It covers source code, configuration, tests, and documentation.

### Project structure

```text
code/
├── authenticator/       Authentication, identity, and sessions
├── collector/           Subject catalog, collections, and teams
├── common/              Shared service helpers
├── encounter/           Encounter history
├── frontend/            Web application
├── game_manager/        Battle logic and rewards
├── gateway/             Public API entry point
├── player_manager/      Registration, profiles, and account lifecycle
├── scripts/             Setup and maintenance scripts
├── shared/              Catalog data, tutorial, and subject artwork
└── tests/               Component, integration, and Docker tests
```

# 🤸 Quickstart ( FARE LINUX E WSL )

For the first setup only, open a terminal in the `code/` directory and create the local certificates:


```sh
./scripts/make-secrets.sh
```

`make-secrets.sh` creates self-signed certificates and Fernet data-encryption keys in two separate bundles: `secrets/` for the application and `secrets-test/` for component tests (including their stubs). It reuses existing certificates and keys; set `REGENERATE_TLS_CERTS=1` only when you intentionally want to replace certificates. Keep both directories out of version control.

Run:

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

These pages are intended as a maintainable reference: add a case to its inventory when adding it to the corresponding Bruno collection, keeping the collection order.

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

# DEVELOPER MOD
mettere guida con foto di uso bruno per test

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

## Point 2 — Data in use

The Gateway and all five backend services apply the shared request hardening in `code/common/secure.py` at their Flask boundaries. Request bodies and form data are limited to 10,000 bytes; multipart requests are limited to 32 parts. The request target is limited to 8,192 bytes, each path segment to 128 printable characters, and the query string to 64 parameter names.

JSON parsing rejects `NaN`/`Infinity`, non-finite floats, integers outside the signed 64-bit range, duplicate object keys, nesting deeper than 64 levels, and strings that are non-printable or longer than 1,000 characters. JSON responses also refuse non-finite numbers. Password-token form requests reject duplicate fields.

Services apply additional validation where data is used: new passwords must be printable and 10–128 characters; player nicknames are limited to 32 characters, avatars to 40, and biographies to 500; encounter IDs, teams, results, timestamps, turn counts, and pagination are checked against their endpoint rules. Malformed input is rejected rather than silently replaced with a usable value.

## Point 3 — Data at rest

Sensitive player fields are encrypted individually with Fernet before being written to SQLite and decrypted when needed by the service. The Authenticator encrypts email addresses and salted scrypt password hashes; the Player Manager encrypts nicknames, avatars, and biographies. The password itself is never stored. Keyed HMAC indexes support email lookup and nickname uniqueness without keeping those values in cleartext. This is field-level encryption, not encryption of the entire SQLite file; fields that do not need confidentiality remain ordinary database values.

`./scripts/make-secrets.sh` generates independent `auth_data_key` and `player_data_key` Fernet keys for both `secrets/` and `secrets-test/`, using the OpenSSL URL-safe Base64 format (`openssl rand -base64 32 | tr '+/' '-_'`). The keys have owner/group read permissions and are mounted into the relevant containers as runtime secrets. They are excluded from Git and from Docker build contexts. Keep the keys private and backed up separately from the SQLite volumes: replacing or losing a key makes its encrypted fields unreadable. The database schema is initialized directly in its encrypted form; the application does not convert an older database format at startup.

# 🙌 DISCLAIMER

While We do our best to detect code anomalies, We cannot guarantee that this software is error-free. Please ensure that you respect users' privacy and have proper authorization to use it. Additionally, while preparing our documentation, we apologize if any information regarding services or implementation choices is missing or incomplete.