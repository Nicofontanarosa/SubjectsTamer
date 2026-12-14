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

<p align="center">
  <img src="docs/img/gameloop.png" alt="Subject Tamer game loop">
</p>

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

### Card example

<p align="center">
  <img src="docs/img/database-systems.jpeg" alt="Database Systems card artwork" width="320">
</p>

**Database Systems** is a **Rare** Computer Science card worth **9 CFU**.

| Attribute | Value |
|---|---|
| Stats (HP / ATK / DEF) | 151 / 18 / 15 |
| Department bonus | +20% ATK when attacking Engineering |
| Department weakness | -20% DEF when attacked by Law |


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
# 🧪 Test execution and verification

Run the test commands from a Linux/WSL clone. Commands below assume the current directory is `code/` unless a `cd` command is shown.

## Prerequisites and versions

The versions used by CI are:

| Tool | Required/CI version | Check |
|---|---|---|
| Docker Engine + Compose plugin | Docker with Compose | `docker --version && docker compose version` |
| Node.js | 22 | `node --version` |
| Bruno CLI | `@usebruno/cli@4.3.0` | `bru --version` |
| Python | 3.12 for CI security jobs; 3.10+ is needed for Locust | `python3 --version` |
| OpenSSL | available on the path | `openssl version` |

Install the exact Bruno CLI version used by CI:

```sh
npm install --global @usebruno/cli@4.3.0
```

Bruno's Developer Mode is required only for the Authenticator component collection. Locust's `locust` and `requests` package versions are not pinned by this repository.

From a clean clone, generate the local certificates and keys once:

```sh
cd code
./scripts/make-secrets.sh
export SECRETS_GID="$(id -g)"
```

`make-secrets.sh` creates `secrets/` for the application and `secrets-test/` for isolated components. The certificate CAs are at `secrets/ca-bundle.pem` and `secrets-test/ca-bundle.pem`. Do not commit them or the Fernet/JWT keys. Set `REGENERATE_TLS_CERTS=1` only if certificates must be replaced intentionally.

Verify Docker and certificate setup before testing:

```sh
docker info
docker compose version
test -f secrets/ca-bundle.pem
test -f secrets-test/ca-bundle.pem
```

## Test inventories

The inventories list the Bruno cases that are defined, not evidence that a run passed:

| Scope | Inventory |
|---|---|
| Authenticator | [Component tests](docs/tests/authenticator.md) |
| Collector | [Component tests](docs/tests/collector.md) |
| Encounter | [Component tests](docs/tests/encounter.md) |
| Game Manager | [Component tests](docs/tests/game-manager.md) |
| Player Manager | [Component tests](docs/tests/player-manager.md) |
| API Gateway and all services | [Integration tests](docs/tests/integration.md) |

## 🧩 Component tests

The component suites use isolated Docker services and seeded SQLite volumes. The component environment uses loopback ports `5006`–`5011` and `secrets-test/ca-bundle.pem`; it does not change the application volumes or use the main stack on port `5000`.

Start all five component stacks:

```sh
export SECRETS_GID="$(id -g)"
docker compose -p collector-tests -f tests/docker_tests/compose.collector.yaml up --build -d --wait
docker compose -p encounter-tests -f tests/docker_tests/compose.encounter.yaml up --build -d --wait
docker compose -p player-manager-tests -f tests/docker_tests/compose.player_manager.yaml up --build -d --wait
docker compose -p game-manager-tests -f tests/docker_tests/compose.game_manager.yaml up --build -d --wait
docker compose -p authenticator-tests -f tests/docker_tests/compose.authenticator.yaml up --build -d --wait
```

Run the suites from `code/tests/component_tests/`.

For the Bruno desktop app:

1. Select `components-environments`.
2. Add `secrets-test/ca-bundle.pem` as a trusted CA.
3. Enable Developer Mode only for the `Authenticator` collection, through the collection's **Shield** menu.
4. Run `Authenticator`, then the other collections in Safe Mode.

With the Bruno CLI:

```sh
cd tests/component_tests
bru run Authenticator --env components-environments --cacert ../../secrets-test/ca-bundle.pem --sandbox=developer
bru run Collector Encounter "Game Manager" "Player Manager" --env components-environments --cacert ../../secrets-test/ca-bundle.pem
```

Success means every Bruno request exits with zero failed assertions and the CLI prints no failed requests. Component data is isolated and seeded by the stacks.

Stop the component stacks and reset their databases:

```sh
cd ../..
export SECRETS_GID="$(id -g)"
docker compose -p collector-tests -f tests/docker_tests/compose.collector.yaml down -v
docker compose -p encounter-tests -f tests/docker_tests/compose.encounter.yaml down -v
docker compose -p player-manager-tests -f tests/docker_tests/compose.player_manager.yaml down -v
docker compose -p game-manager-tests -f tests/docker_tests/compose.game_manager.yaml down -v
docker compose -p authenticator-tests -f tests/docker_tests/compose.authenticator.yaml down -v
```

After the next `up`, the seed containers recreate fresh test data.

## 🔗 Integration tests

The integration suite runs against the complete application through the Gateway at `https://localhost:5000`. The suite creates, updates, and deletes its own player data and should be run against a clean application database.

Start the application with the deterministic battle fixture:

```sh
export SECRETS_GID="$(id -g)"
docker compose -f docker-compose.yml -f tests/docker_tests/docker-compose.integration-battle.yml up --build -d --wait
curl --fail --cacert secrets/ca-bundle.pem https://localhost:5000/health
```

The override is applied to Game Manager and makes the boss victory repeatable. It must remain active through the `04_Battle`, `05_Cross-service_Verification`, and `06_Cleanup` folders.

For Bruno desktop, open `tests/integration_tests`, select `integration-environments`, and configure `secrets/ca-bundle.pem` as the custom CA. Run the folders in numerical order. Use `secrets/ca-bundle.pem`, not the component-test CA.

Run the complete collection with the CLI:

```sh
cd tests/integration_tests
bru run Integration --env integration-environments --cacert ../../secrets/ca-bundle.pem -r
```

Success means all folders complete, Bruno reports zero failed assertions, and the cleanup folder removes the test player and battle state. If a run fails before cleanup, stop and reset the application volumes before retrying.

Restore normal gameplay and stop the integration stack:

```sh
cd ../..
docker compose -f docker-compose.yml up -d --build --force-recreate game-manager
docker compose -f docker-compose.yml -f tests/docker_tests/docker-compose.integration-battle.yml down -v
```

Do not use the deterministic catalog for normal gameplay. `down -v` deletes application player, collection, encounter, and battle data.

## 📈 Load tests with Locust

Run these commands from `code/`. Generate the application certificates first if needed. This dedicated Compose project runs a separate copy of the Gateway and all backend services; its five named data volumes are distinct and start empty, so the main application databases are not read or modified. The test Gateway publishes only on `127.0.0.1:5001`, with registration and login limits raised to 500 attempts per 60-second window. The ordinary application stack keeps its own Gateway on port 5000 and its normal limits. Load-test files are in `tests/load_test/`.

Start the isolated stack and wait for every service to become healthy:

```sh
export SECRETS_GID="$(id -g)"
docker compose -p subjectstamer-loadtest \
  -f docker-compose.yml -f tests/load_test/docker-compose.loadtest.yml \
  up -d --build --wait
```

Install Locust and the account setup dependency in a project-local virtual environment:

```sh
python3 -m venv .venv-loadtest
. .venv-loadtest/bin/activate
python -m pip install --upgrade pip
python -m pip install locust requests
```

Create the fixed pool of 150 accounts through the isolated public Gateway:

```sh
python tests/load_test/create_loadtest_users.py
```

On the first run, the script generates one random password for the 150 test accounts without prompting, then stores it with the account credentials in `tests/load_test/.loadtest_users.json` with owner-only permissions; this file is Git-ignored. Keep this file: later runs use it to authenticate and reuse existing accounts instead of registering duplicates. Existing-account progress is printed once per 10 accounts, while each newly created account is reported immediately. Registration uses a 5-second connect timeout and 35-second response timeout. It retries transient network errors, `429` responses (respecting `Retry-After`), and `5xx` responses up to five times with backoff. If a registration response is lost, it checks whether the account was created before retrying.

The account pool supports up to 150 virtual users, with one account per user. Each user logs in once, starts one battle, attacks until a win or loss, and checks that the result appears in its encounter history. Choose one of these commands to run with 10, 50, or 100 users:

```sh
locust -f tests/load_test/locustfile.py --headless \
  --users 10 --spawn-rate 5 --run-time 5m --stop-timeout 60 \
  --exit-code-on-error 1

locust -f tests/load_test/locustfile.py --headless \
  --users 50 --spawn-rate 5 --run-time 5m --stop-timeout 60 \
  --exit-code-on-error 1

locust -f tests/load_test/locustfile.py --headless \
  --users 100 --spawn-rate 5 --run-time 5m --stop-timeout 60 \
  --exit-code-on-error 1
```

Locust targets `https://localhost:5001` and verifies the Gateway using `secrets/ca-bundle.pem`. The 5-minute run time is a safety limit; Locust exits early once every requested virtual user has either verified its battle or failed. Other active battles are allowed to finish after a failure, but the test still reports an error unless every requested virtual user completes and verifies its battle. The battle `POST` requests have a 45-second client timeout and are deliberately not retried: after a timeout, retrying an attack could apply the action twice. This load test requires a single-process Locust runner; distributed worker mode is not supported.

### View results in the Locust web UI

Keep the isolated Docker stack running, activate the load-test virtual environment from `code/`, and start Locust without `--headless`:

```sh
. .venv-loadtest/bin/activate
locust -f tests/load_test/locustfile.py --web-host 127.0.0.1 --web-port 8089
```

Open [http://127.0.0.1:8089](http://127.0.0.1:8089). On the start page, set **Number of users** to `100` and **Spawn rate** to `10`, leave the host at the test Gateway (`https://localhost:5001`), and start the run. The GUI is bound to loopback, so it is not exposed to other machines on the network.

Use **Statistics** to inspect request counts, response times, and failures; **Charts** for live response-time/request-rate graphs; and **Failures** or **Exceptions** for error details. With the example setting of 100 users, a successful run should show 100 logins, 100 battle starts, 100 encounter-history verifications, a variable number of battle actions, and zero failures. Locust stops the run automatically after every requested virtual user has either verified its battle or failed; the GUI remains available to inspect the final statistics. Use the statistics page's CSV download controls if you want to save the results.

When finished, stop the Locust web server with `Ctrl+C`, then exit the Python virtual environment:

```sh
deactivate
```

The test intentionally keeps its data. Each run appends 100 encounters, and victories add rewards to those players' collections; repeated runs therefore reuse progressed accounts, which may eventually collect every subject.

The test data remains in the dedicated load-test volumes and the account file. Do not run `docker compose down -v`; it would delete those test databases. To stop the containers while preserving all test data, use:

```sh
docker compose -p subjectstamer-loadtest \
  -f docker-compose.yml -f tests/load_test/docker-compose.loadtest.yml stop
```

To remove load-test data and start with a clean pool:

```sh
docker compose -p subjectstamer-loadtest \
  -f docker-compose.yml -f tests/load_test/docker-compose.loadtest.yml down -v
rm -f tests/load_test/.loadtest_users.json
```

This deletes the five dedicated load-test volumes and the saved account credentials. The next run must create the account pool again. It does not delete the normal application volumes.

## Other checks and CI

Two GitHub Actions workflows are provided:

| Workflow | Trigger | Checks |
|---|---|---|
| `.github/workflows/ci.yml` | push and pull request | Component and integration Bruno suites with Node.js 22 and Bruno CLI 4.3.0 |
| `.github/workflows/Security_CI.yml` | push to `main` and pull request to `main` | Python 3.12 static/dependency/secret checks and Docker image/configuration scans |

Run the CI workflows by pushing a branch and opening a pull request, or trigger the GitHub Actions page for `workflow_dispatch` only if the workflow has that event configured. A passing CI run requires zero failed Bruno cases and zero findings that the workflows configure as blocking.

For local security checks, use a Python 3.12 environment:

```sh
python3 -m pip install bandit pip-audit
bandit -r code/collector code/encounter code/game_manager \
  code/player_manager code/gateway code/authenticator code/common \
  --severity-level high

for f in code/collector/requirements.txt code/encounter/requirements.txt \
  code/game_manager/requirements.txt code/player_manager/requirements.txt \
  code/gateway/requirements.txt code/authenticator/requirements.txt; do
  pip-audit -r "$f"
done
```

Bandit should report no findings at or above the `HIGH` severity threshold configured in CI. `pip-audit` should find no vulnerable dependencies in the audited requirement sets.

To reproduce the Trivy checks, install the [Trivy CLI](https://trivy.dev/) and run:

```sh
trivy fs --scanners vuln,misconfig,secret --severity CRITICAL \
  --exit-code 1 --ignorefile .trivyignore .

for service in collector encounter game_manager player_manager gateway authenticator frontend; do
  docker build -t "ci-$service" -f "./code/$service/Dockerfile" ./code
  trivy config --severity CRITICAL --exit-code 1 \
    --ignorefile .trivyignore "./code/$service/Dockerfile"
  trivy image --severity CRITICAL --ignore-unfixed \
    --exit-code 1 --ignorefile .trivyignore "ci-$service"
done
```

These commands require no critical Trivy vulnerability, misconfiguration, or secret finding.

## Recovery and reset

- Component tests: `down -v` recreates fresh seeded databases on the next start.
- Integration tests: `down -v` deletes normal application data. Use it only when that data is disposable.
- Load tests: `stop` preserves the dedicated volumes and account file; `down -v` plus `rm -f tests/load_test/.loadtest_users.json` fully resets them.
- To stop and preserve normal application data: `docker compose down`.
- To delete normal application data: `docker compose down --volumes`.
- If a certificate or key is changed, regenerate it as described above and restart containers with `--force-recreate`; approve both the gateway and frontend certificates again in the browser.
- If a container remains unhealthy, inspect logs with `docker compose logs <service>` and verify that `SECRETS_GID` equals `id -g`.

## Point 2 — Data in use

The Gateway and all five backend services apply the shared request hardening in `code/common/secure.py` at their Flask boundaries. Request bodies and form data are limited to 10,000 bytes; multipart requests are limited to 32 parts. The request target is limited to 8,192 bytes, each path segment to 128 printable characters, and the query string to 64 parameter names.

JSON parsing rejects `NaN`/`Infinity`, non-finite floats, integers outside the signed 64-bit range, duplicate object keys, nesting deeper than 64 levels, and strings that are non-printable or longer than 1,000 characters. JSON responses also refuse non-finite numbers. Password-token form requests reject duplicate fields.

Services apply additional validation where data is used: new passwords must be printable and 10–128 characters; player nicknames are limited to 32 characters, avatars to 40, and biographies to 500; encounter IDs, teams, results, timestamps, turn counts, and pagination are checked against their endpoint rules. Malformed input is rejected rather than silently replaced with a usable value.

## Point 3 — Data at rest

Sensitive player fields are encrypted individually with Fernet before being written to SQLite and decrypted when needed by the service. The Authenticator encrypts email addresses and salted scrypt password hashes; the Player Manager encrypts nicknames, avatars, and biographies. The password itself is never stored. Keyed HMAC indexes support email lookup and nickname uniqueness without keeping those values in cleartext. This is field-level encryption, not encryption of the entire SQLite file; fields that do not need confidentiality remain ordinary database values.

`./scripts/make-secrets.sh` generates independent `auth_data_key` and `player_data_key` Fernet keys for both `secrets/` and `secrets-test/`, using the OpenSSL URL-safe Base64 format (`openssl rand -base64 32 | tr '+/' '-_'`). The keys have owner/group read permissions and are mounted into the relevant containers as runtime secrets. They are excluded from Git and from Docker build contexts. Keep the keys private and backed up separately from the SQLite volumes: replacing or losing a key makes its encrypted fields unreadable. The database schema is initialized directly in its encrypted form; the application does not convert an older database format at startup.

# 🙌 DISCLAIMER

While We do our best to detect code anomalies, We cannot guarantee that this software is error-free. Please ensure that you respect users' privacy and have proper authorization to use it. Additionally, while preparing our documentation, we apologize if any information regarding services or implementation choices is missing or incomplete.