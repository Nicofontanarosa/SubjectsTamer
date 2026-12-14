# 🎓 Subject Tamer

### 👥 Authors and acknowledgments

This project was developed by the GRASP group as part of an academic project at the [University of Pisa](https://github.com/Unipisa). The contributors are:

* [@diperanto](https://github.com/diperanto) | a.diperna@studenti.unipi.it
* [@riccardo-cristofani](https://github.com/riccardo-cristofani) | r.cristofani@studenti.unipi.it
* [@SaraCroft02](https://github.com/SaraCroft02) | s.boscardin1@studenti.unipi.it
* [@Nicofontanarosa](https://github.com/Nicofontanarosa) | n.fontanarosa@studenti.unipi.it

All team members contributed to the initial **design and planning** phase, including defining **user stories** and designing the system **architecture**.

| Team member | Microservices covered | Activities and responsibilities |
| :--- | :--- | :--- |
| **Nicolò Fontanarosa** | Collector | • Collector component testing<br>• Data security (in use, in transit, and at rest) |
| **Sara Boscardin** | Encounter | • Encounter component testing<br>• Integration and performance testing<br>• CI/CD pipelines (GitHub Actions) |
| **Antonio Di Perna** | Player Manager, Authenticator, Gateway | • Player Manager and Authenticator component testing<br>• Access security |
| **Riccardo Cristofani** | Game Manager | • Game Manager component testing<br>• Security analysis and assessment |

## 🏓 Tools and versions

- **Run the application:** Docker Engine or Docker Desktop with the Docker Compose v2 plugin, and Git. Linux or WSL is recommended.
- **Containers:** Python 3.12.10 and nginx-unprivileged 1.31.
- **Python packages:** pinned in each service's `requirements.txt` (Flask 3.1.3, Gunicorn 23.0.0, Requests 2.33.0, and service-specific cryptography packages).
- **API tests:** Node.js 22 and Bruno CLI 4.3.0 (the versions used in CI).
- **Load tests:** Python 3 with `venv`, Locust, and Requests (`pip install locust requests`).
- OpenSSL is used to generate local certificates. `curl` is optional for checking the Gateway.

## 🚸 About the project

Subject Tamer is a single-player card game inspired by the University of Pisa. Each card represents a [university course](docs/game-subject.md) and has its own artwork. The browser client is written in plain JavaScript, while backend services manage the game logic and player progress.

## 🎲 Product overview

Players, known as **Tamers**, collect university subjects as monsters and use them in encounters. They can:
* **Build custom teams:** Assemble a team from their collection before an encounter.
* **Complete encounters:** Fight bosses and add the defeated subject to their collection after a victory.
* **Review history:** View records of completed encounters.
* **Read the tutorial:** Learn the game's objective and rules.

The ultimate goal of the game is to graduate by battling, defeating, and acquiring all available university subjects.

<p align="center">
  <img src="docs/img/gameloop.png" alt="Subject Tamer game loop">
</p>

## ❍ Game Loop

1. **Register and claim your starter team:** Sign up with an email address, password, and Tamer name. You receive **three distinct, randomly selected 6- or 9-CFU cards** for your starting team.
2. **Manage your collection and team:** Browse your subjects and the full catalog. Customize and save an active team of **exactly three distinct cards**.
3. **Start an encounter:** The boss's HP, Attack, and Defense receive a **150% increase (a 2.5× multiplier)**, and a coin toss determines who acts first.
4. **Fight and earn rewards:** Choose a living team member to attack. The boss retaliates against a randomly selected living team member:
   * **Victory:** The boss's normal, unboosted card is added to your collection. You will not encounter a subject you already own.
   * **Defeat:** You receive no new subject.
5. **Review your progress:** Check your encounter history and progress toward graduation. Your team is **fully healed after every completed encounter**, and there are **no stamina limits**.

### Combat Rules & Department Wheel

Departmental matchups follow a cyclical advantage wheel:

* **Computer Science** beats **Engineering**
* **Engineering** beats **Medicine and Surgery**
* **Medicine and Surgery** beats **Law**
* **Law** beats **Computer Science**

When an attacker has a department advantage:
* The attacker gains **+20% Attack**.
* The defender's Defense is reduced by **20%**.

**Stat scaling and variance:** Base HP, Attack, and Defense come from catalog values or are scaled according to CFU. Each stat then receives an independent, stable pseudo-random **reduction of 0–10 points per card**.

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

# 🤸 Quickstart

For the first setup only, open a terminal in the `code/` directory and create the local certificates:

```sh
./scripts/make-secrets.sh
```

`make-secrets.sh` creates self-signed certificates and Fernet data-encryption keys in two separate bundles: `secrets/` for the application and `secrets-test/` for component tests (*including their stubs*). It reuses existing certificates and keys; set `REGENERATE_TLS_CERTS=1` only when you intentionally want to replace certificates. Keep both directories out of version control.

Then start the backend:

```sh
export SECRETS_GID="$(id -g)"
docker compose up --build
```

`SECRETS_GID` lets the non-root containers read their mounted private keys through a restricted supplementary group; do not start the services as root.

Wait until all services report that they are healthy, including `gateway-1`. Before opening the frontend, visit [https://localhost:5000/health](https://localhost:5000/health) in your browser and accept the self-signed **Gateway** certificate for local development:

<p align="center">
  <img src="docs/img/1.png" alt="certificate" width="320">
</p>

The page should display the Gateway health response. Keep the backend terminal running. In a second terminal, from the same `code/` directory, set the same group ID and start the standalone frontend container:

```sh
export SECRETS_GID="$(id -g)"
docker build -f frontend/Dockerfile -t monster-tamer-frontend .
docker run --rm --group-add "$SECRETS_GID" \
  -p 127.0.0.1:8000:8443 \
  -v "$PWD/secrets/frontend.crt:/run/secrets/cert:ro" \
  -v "$PWD/secrets/frontend.key:/run/secrets/key:ro" \
  monster-tamer-frontend
```

Open [https://localhost:8000](https://localhost:8000). The frontend uses its own self-signed certificate, which you must also accept. After accepting both certificates, register a Tamer and start playing. The frontend connects only to the API Gateway; it never calls an internal service or database. Its container runs separately from Compose and is not attached to the backend network.

To check the API certificate from a terminal, run `curl --cacert secrets/ca-bundle.pem https://localhost:5000/health`. A client without the bundle should reject the self-signed certificate.

To stop the frontend, press `Ctrl+C` in its terminal. To stop the backend services, press `Ctrl+C` in the Compose terminal, then run:

```sh
SECRETS_GID="$(id -g)" docker compose down
```

This stops the services but preserves player accounts, collections, and history. To permanently delete that data as well, run `docker compose down --volumes` instead.

# 🧪 Test execution and verification

Run the test commands from a repository clone on Linux or WSL. Unless a `cd` command says otherwise, run them from `code/`.

## Prerequisites and versions

The versions used by CI are:

| Tool | Required/CI version | Check |
|---|---|---|
| Docker Engine + Compose plugin | Docker with Compose | `docker --version && docker compose version` |
| Node.js | 22 | `node --version` |
| Bruno CLI | `@usebruno/cli@4.3.0` | `bru --version` |
| Python | 3.12 for CI security jobs; 3.10+ is needed for Locust | `python3 --version` |
| OpenSSL | available on the path | `openssl version` |

Install the required tools:

Install **Node.js 22**, which includes npm, using the official [Node.js download instructions](https://nodejs.org/en/download). Verify the installation:

```sh
node --version
npm --version
```

Then install Bruno:

```sh
npm install --global @usebruno/cli@4.3.0
```

Bruno's **Developer Mode** is required only for the Authenticator component collection. Locust's `locust` and `requests` package versions are not pinned by this repository.

From a clean clone, generate the local certificates and keys once:

```sh
cd code
./scripts/make-secrets.sh
export SECRETS_GID="$(id -g)"
```

`make-secrets.sh` creates `secrets/` for the application and `secrets-test/` for isolated components. The certificate CAs are at `secrets/ca-bundle.pem` and `secrets-test/ca-bundle.pem`. Set `REGENERATE_TLS_CERTS=1` only if certificates must be replaced intentionally.

Verify Docker and certificate setup before testing:

```sh
docker info
docker compose version
test -f secrets/ca-bundle.pem
test -f secrets-test/ca-bundle.pem
```

## Test inventories

These inventories list the Bruno cases defined in the repository; they do not prove that a particular test run passed.

| Scope | Inventory |
|---|---|
| Authenticator | [Component tests](docs/tests/authenticator.md) |
| Collector | [Component tests](docs/tests/collector.md) |
| Encounter | [Component tests](docs/tests/encounter.md) |
| Game Manager | [Component tests](docs/tests/game-manager.md) |
| Player Manager | [Component tests](docs/tests/player-manager.md) |
| API Gateway and all services | [Integration tests](docs/tests/integration.md) |

## 🧩 Component tests

The component suites use isolated Docker services and seeded SQLite volumes. They use loopback ports `5006`–`5011` and `secrets-test/ca-bundle.pem`; they do not modify the application volumes or use the main stack on port `5000`.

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

To run the tests in Bruno Desktop, open `code/tests/component_tests/opencollection.yml`, then:

1. Select `components-environments`.
2. Add `secrets-test/ca-bundle.pem` as a trusted CA.
3. Enable Developer Mode only for the `Authenticator` collection, through the collection's **Shield** menu.
4. Run `Authenticator`, then run the other collections in Safe Mode.

<p align="center">
  <img src="docs/img/test1.png" alt="test" width="320">
<img src="docs/img/test2.png" alt="test" width="320">
</p>

With the Bruno CLI:

```sh
cd tests/component_tests
bru run Authenticator --env components-environments --cacert ../../secrets-test/ca-bundle.pem --sandbox=developer
bru run Collector Encounter "Game Manager" "Player Manager" --env components-environments --cacert ../../secrets-test/ca-bundle.pem
```

The component run succeeds when every request passes its assertions and the CLI reports no failed requests. Each stack uses isolated, seeded test data.

Stop the component stacks and reset their databases:

```sh
export SECRETS_GID="$(id -g)"
docker compose -p collector-tests -f tests/docker_tests/compose.collector.yaml down -v
docker compose -p encounter-tests -f tests/docker_tests/compose.encounter.yaml down -v
docker compose -p player-manager-tests -f tests/docker_tests/compose.player_manager.yaml down -v
docker compose -p game-manager-tests -f tests/docker_tests/compose.game_manager.yaml down -v
docker compose -p authenticator-tests -f tests/docker_tests/compose.authenticator.yaml down -v
```

The seed containers create fresh test data the next time the stacks are started.

## 🔗 Integration tests

The integration suite runs against the complete application through the Gateway at `https://localhost:5000`. It creates, updates, and deletes its own player data, so run it against a clean application database.

Start the application with the deterministic battle fixture:

```sh
export SECRETS_GID="$(id -g)"
docker compose -f docker-compose.yml -f tests/docker_tests/docker-compose.integration-battle.yml up --build -d --wait
```

The override gives Game Manager a deterministic boss, making the victory test repeatable. Keep it enabled through the `04_Battle`, `05_Cross-service_Verification`, and `06_Cleanup` folders.

For Bruno desktop, open `tests/integration_tests`, select `integration-environments`, and configure `secrets/ca-bundle.pem` as the custom CA. Run the folders in numerical order. Use `secrets/ca-bundle.pem`, not the component-test CA.

Run the complete collection with the CLI:

```sh
cd tests/integration_tests
bru run Integration --env integration-environments --cacert ../../secrets/ca-bundle.pem -r
```

The integration run succeeds when all folders complete, Bruno reports no failed assertions, and the cleanup folder removes the test player and battle state. If a run fails before cleanup, stop the stack and reset its volumes before retrying.

Restore normal gameplay and stop the integration stack:

```sh
docker compose -f docker-compose.yml up -d --build --force-recreate game-manager
docker compose -f docker-compose.yml -f tests/docker_tests/docker-compose.integration-battle.yml down -v
```

Do not use the deterministic catalog for normal gameplay. The `down -v` command deletes application player, collection, encounter, and battle data.

## 📈 Load testing with Locust

Run these commands from `code/`. Generate the application certificates first if needed. This dedicated Compose project runs a separate copy of the Gateway and all backend services. Its five named data volumes start empty and are separate from the main application volumes, so the main databases are not read or modified. The test Gateway is published only on `127.0.0.1:5001` and allows up to 500 registration and login attempts per 60-second window. The regular application Gateway remains on port 5000 with its normal limits. Load-test files are in `tests/load_test/`.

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

On the first run, the script generates one random password for all 150 test accounts and saves the credentials in `tests/load_test/.loadtest_users.json` with owner-only permissions. This Git-ignored file is needed to reuse the accounts on later runs instead of registering duplicates. Progress for existing accounts is printed every 10 accounts; each newly created account is reported immediately. Registration uses a 5-second connection timeout and a 35-second response timeout. It retries transient network errors, `429` responses (respecting `Retry-After`), and `5xx` responses up to five times with backoff. If a registration response is lost, the script checks whether the account was created before retrying.

The shared account pool supports up to 150 virtual users, with one account per user. Both Locust files read the same `tests/load_test/.loadtest_users.json`; each virtual user is assigned a unique account. The battle workload logs in once, starts one battle, attacks until a win or loss, and checks that the result appears in encounter history. Choose one of these commands to run it with 10, 50, or 100 users:

```sh
locust -f tests/load_test/battle_locustfile.py --headless \
  --users 10 --spawn-rate 5 --run-time 5m --stop-timeout 60 \
  --exit-code-on-error 1 --only-summary --loglevel CRITICAL

locust -f tests/load_test/battle_locustfile.py --headless \
  --users 50 --spawn-rate 5 --run-time 5m --stop-timeout 60 \
  --exit-code-on-error 1 --only-summary --loglevel CRITICAL

locust -f tests/load_test/battle_locustfile.py --headless \
  --users 100 --spawn-rate 5 --run-time 5m --stop-timeout 60 \
  --exit-code-on-error 1 --only-summary --loglevel CRITICAL
```

The read-only workload repeatedly reads player profiles, collections, the monster catalog, encounter history, and tutorial information. It also fetches one monster image per virtual user to cover the artwork endpoint. It refreshes authentication before the five-minute access token expires. Its tasks are weighted to favor collections and catalog browsing, and each user waits 1–3 seconds between tasks. Run it with the same account counts:

```sh
locust -f tests/load_test/exploration_locustfile.py --headless \
  --users 10 --spawn-rate 5 --run-time 1m --stop-timeout 10 \
  --exit-code-on-error 1 --only-summary --loglevel CRITICAL

locust -f tests/load_test/exploration_locustfile.py --headless \
  --users 50 --spawn-rate 5 --run-time 1m --stop-timeout 10 \
  --exit-code-on-error 1 --only-summary --loglevel CRITICAL

locust -f tests/load_test/exploration_locustfile.py --headless \
  --users 100 --spawn-rate 5 --run-time 1m --stop-timeout 10 \
  --exit-code-on-error 1 --only-summary --loglevel CRITICAL
```

Both workloads target `https://localhost:5001` and verify the Gateway using `secrets/ca-bundle.pem`. The battle run time is a safety limit; Locust exits early once every requested virtual user has either verified its battle or failed. Other active battles are allowed to finish after a failure, but the test still reports an error unless every requested virtual user completes and verifies its battle. The battle `POST` requests have a 45-second client timeout and are deliberately not retried: after a timeout, retrying an attack could apply the action twice. The exploration workload is read-only and runs for the requested duration. Both load tests require a single-process Locust runner; distributed worker mode is not supported.

Headless runs use `--only-summary --loglevel CRITICAL` to suppress progress and application log messages and print only the final request-statistics and response-time percentile tables (plus the failure table when requests fail).

### View results in the Locust web UI

Keep the isolated Docker stack running, activate the load-test virtual environment from `code/`, and start Locust without `--headless`:

```sh
. .venv-loadtest/bin/activate
locust -f tests/load_test/battle_locustfile.py --web-host 127.0.0.1 --web-port 8089 --loglevel CRITICAL
# Or select the read-only workload:
locust -f tests/load_test/exploration_locustfile.py --web-host 127.0.0.1 --web-port 8089 --loglevel CRITICAL
```

Open [http://127.0.0.1:8089](http://127.0.0.1:8089). On the start page, set **Number of users** to `100` and **Spawn rate** to `10`, leave the host at the test Gateway (`https://localhost:5001`), and start the run. The GUI is bound to loopback, so it is not exposed to other machines on the network.

Use **Statistics** to inspect request counts, response times, and failures; **Charts** for live response-time/request-rate graphs; and **Failures** or **Exceptions** for error details. The battle workload should show one login, battle start, and encounter-history verification per successful user, plus a variable number of battle actions. The exploration workload runs until its configured duration and reports the read and image requests separately. The GUI remains available to inspect final statistics; use the statistics page's CSV download controls if you want to save the results.

When finished, stop the Locust web server with `Ctrl+C`, then exit the Python virtual environment:

```sh
deactivate
```

The battle test intentionally keeps its data. Each run appends encounters, and victories add rewards to those players' collections; repeated runs therefore reuse progressed accounts, which may eventually collect every subject. The exploration test only reads data and does not alter player state.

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

The repository includes two GitHub Actions workflows:

| Workflow | Trigger | Checks |
|---|---|---|
| `.github/workflows/ci.yml` | push and pull request | Component and integration Bruno suites with Node.js 22 and Bruno CLI 4.3.0 |
| `.github/workflows/Security_CI.yml` | push to `main` and pull request to `main` | Python 3.12 static/dependency/secret checks and Docker image/configuration scans |

The test workflow runs on pushes and pull requests. The security workflow runs on pushes to `main` and pull requests targeting `main`. A run passes when all Bruno checks succeed and no blocking security findings are reported.

# 🔐 Security checks

Run the local security checks below from the `code/` directory, using a Python 3.12 environment:

Install Bandit and pip-audit:

```sh
python3 -m pip install bandit pip-audit
```

Run the Bandit scan in code directory:

```sh
bandit -r collector encounter game_manager \
  player_manager gateway authenticator common \
  --severity-level high
```

Run the dependency audits:

```sh
for f in collector/requirements.txt encounter/requirements.txt \
  game_manager/requirements.txt player_manager/requirements.txt \
  gateway/requirements.txt authenticator/requirements.txt; do
  pip-audit -r "$f"
done
```

Bandit should report no findings at or above the `HIGH` severity threshold configured in CI. `pip-audit` should report no vulnerable dependencies in the audited requirements.

To reproduce the Trivy checks, install the [Trivy CLI](https://trivy.dev/) and run:

```sh
trivy fs --scanners vuln,misconfig,secret --severity CRITICAL \
  --exit-code 1 --ignorefile ../.trivyignore ..

for service in collector encounter game_manager player_manager gateway authenticator frontend; do
  docker build -t "ci-$service" -f "./$service/Dockerfile" ./
  trivy config --severity CRITICAL --exit-code 1 \
    --ignorefile ../.trivyignore "./$service/Dockerfile"
  trivy image --severity CRITICAL --ignore-unfixed \
    --exit-code 1 --ignorefile ../.trivyignore "ci-$service"
done
```

The scans pass when Trivy reports no critical vulnerabilities, misconfigurations, or secrets.

## 🏥 Recovery and reset

- Component tests: `down -v` recreates fresh seeded databases on the next start.
- Integration tests: `down -v` deletes normal application data. Use it only when that data is disposable.
- Load tests: `stop` preserves the dedicated volumes and account file; `down -v` plus `rm -f tests/load_test/.loadtest_users.json` fully resets them.
- To stop and preserve normal application data: `docker compose down`.
- To delete normal application data: `docker compose down --volumes`.
- If a certificate or key is changed, regenerate it as described above and restart containers with `--force-recreate`; approve both the gateway and frontend certificates again in the browser.
- If a container remains unhealthy, inspect logs with `docker compose logs <service>` and verify that `SECRETS_GID` equals `id -g`.


# 🙌 DISCLAIMER

Although we do our best to detect code anomalies, we cannot guarantee that this software is error-free. Please respect users' privacy and ensure that you have proper authorization to use it. We apologize if any information about the services or implementation choices is missing or incomplete.