# 🫩 Repository file index

This index covers files tracked by Git. Repeated files are grouped with path patterns; local files ignored by Git, such as generated secrets, are not listed.

| Path | What it does |
|---|---|
| `.github/workflows/ci.yml` | Builds the services and runs component and integration tests in GitHub Actions. |
| `.github/workflows/Security_CI.yml` | Runs static analysis, dependency audits, secret scanning, and Docker image security checks. |
| `.gitignore` | Excludes local editor and OS files, archives, secrets, virtual environments, dependencies, caches, and build output. |
| `.trivyignore` | Lists vulnerability findings intentionally excluded from Trivy scans, with rationale where applicable. |
| `README.md` | Project overview, setup instructions, API documentation links, and test guidance. |
| `code/.dockerignore` | Keeps local secrets, environment files, Git metadata, caches, and archives out of Docker build contexts. |
| `code/.gitignore` | Excludes generated secrets, local environment files, SQLite databases, and Python test/cache files. |
| `code/docker-compose.yml` | Defines the local application stack, service dependencies, health checks, TLS secrets, and persistent data volumes. |
| `code/authenticator/**` | Authenticator service: credentials, password handling, sessions, tokens, persistence, dependencies, and container setup. |
| `code/collector/**` | Collector service: card catalog, artwork, player collections, and team validation. |
| `code/common/__init__.py` | Marks `common` as an importable Python package. |
| `code/common/authorization_policy.py` | Defines shared service caller/path/method rules and player role and resource-ownership checks. |
| `code/common/game.py` | Loads the shared card catalog into a list and ID lookup map, and creates standard JSON error responses. |
| `code/common/secure.py` | Hardens Flask requests: rejects duplicate JSON keys, NaN/Infinity, non-finite floats, and integers outside the signed 64-bit range; requires printable strings of at most 1,000 characters; caps bodies at 10,000 bytes (413), path plus query at 8,192 bytes, path segments at 128 characters, JSON nesting at 64 levels, and distinct query keys at 64. |
| `code/common/secure_data.py` | Encrypts and decrypts sensitive text with Fernet and creates keyed digests for privacy-preserving lookups. |
| `code/common/service_auth.py` | Authenticates service-to-service requests, enforces caller/path/method policies, and verifies player sessions for protected service calls. |
| `code/common/storage.py` | Opens SQLite databases in the configured data directory with named columns, foreign-key checks, and WAL mode. |
| `code/encounter/**` | Encounter service: encounter-history routes, persistence, dependencies, and container setup. |
| `code/frontend/**` | Browser client and its Nginx/TLS container configuration. |
| `code/game_manager/**` | Game Manager battle lifecycle and resolution, its focused unit test, dependencies, and container setup. |
| `code/gateway/**` | Public API Gateway routes, authentication and authorization checks, rate limiting, registration and login request composition, and forwarding to backend services. |
| `code/player_manager/**` | Player profiles and account lifecycle coordination, tutorial route, persistence, dependencies, and container setup. |
| `code/scripts/make-secrets.sh` | Creates Git-ignored `secrets/` and `secrets-test/` bundles with self-signed TLS certificate/key pairs, `ca-bundle.pem`, RSA JWT signing keys, Fernet data-encryption keys, and application service-to-service credentials. Public certificates, CA bundles, and the JWT public key use mode `644`; private keys and data/service secrets use `640`, readable only by the owner and authorized group. It does not create a database password; services use SQLite. |
| `code/*/Dockerfile` | Builds the seven application and frontend images. All run as non-root users: the six backend services use `USER 10001:10001` (`appuser`), and the frontend uses `USER 101` with unprivileged Nginx. Backend Flask services run under Gunicorn with TLS certificates and keys mounted at `/run/secrets/cert` and `/run/secrets/key`; Nginx serves the static files. |
| `code/tests/load_test/create_loadtest_users.py` | Creates and reuses test accounts through the isolated Gateway for load testing. |
| `code/tests/load_test/docker-compose.loadtest.yml` | Isolates the load-test Gateway port, rate limits, and persistent data volumes. |
| `code/tests/load_test/battle_locustfile.py` | Authenticated Locust workload for completing and verifying battles. |
| `code/tests/load_test/exploration_locustfile.py` | Authenticated read-only Locust workload for player data, catalog, tutorial, encounter history, and monster artwork. |
| `code/shared/catalog.json` | Main card catalog shared by the game services. |
| `code/shared/catalog-test.json` | Small card catalog fixture for component tests. |
| `code/shared/catalog-battle-integration.json` | Deterministic catalog fixture used by battle integration tests. |
| `code/shared/tutorial.json` | Tutorial rules returned by the Player Manager. |
| `code/shared/assets/**/*.jpg` | JPEG artwork for cards in the catalog, organized by department. |
| `code/shared/assets/**/*.jpeg` | JPEG artwork for cards in the catalog, organized by department. |
| `code/tests/component_tests/Authenticator/**` | Bruno component requests and assertions for Authenticator behavior. |
| `code/tests/component_tests/Collector/**` | Bruno component requests and assertions for Collector behavior. |
| `code/tests/component_tests/Encounter/**` | Bruno component requests and assertions for Encounter behavior. |
| `code/tests/component_tests/Game Manager/**` | Bruno component requests and assertions for Game Manager behavior. |
| `code/tests/component_tests/Player Manager/**` | Bruno component requests and assertions for Player Manager behavior. |
| `code/tests/component_tests/environments/*.yml` | Bruno environment variables and service URLs for component tests. |
| `code/tests/component_tests/opencollection.yml` | Bruno collection metadata for the component-test suite. |
| `code/tests/component_tests/.gitignore` | Excludes local Bruno environment files, dependencies, and OS files from version control. |
| `code/tests/docker_tests/**` | Isolated test Compose files, stub-service Dockerfiles and apps, and scripts that seed component-test databases. |
| `code/tests/integration_tests/Integration/**` | Bruno end-to-end scenarios and folder metadata covering Gateway, registration, player state, battles, history, and cleanup. |
| `code/tests/integration_tests/environments/*.yml` | Bruno environment variables and Gateway URL for integration tests. |
| `code/tests/integration_tests/opencollection.yml` | Bruno collection metadata for the integration-test suite. |
| `docs/index.html` | Entry page for the published interactive API documentation. |
| `docs/FILE_INDEX.md` | This index of repository paths and their purpose. |
| `docs/openapi/*.yaml` | OpenAPI contracts for the Gateway and the Authenticator, Collector, Encounter, Game Manager, and Player Manager services. |
| `docs/game-subject.md` | English-language inventory of game subjects, CFU, departments, and game IDs. |
| `docs/tests/*.md` | Human-readable inventories of the Bruno component and integration test cases, in suite order. |
| `docs/img/*` | Card artwork, game loop diagram, and screenshots used in the README. |
| `docs/pdf/GRASP_Backlog.pdf` | Project backlog documentation. |
