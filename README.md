# MigLint · Zero-Downtime Schema Migration Linter & Lock Analyzer

A waiting schema change can delay ordinary queries before the database changes a single row. MigLint analyzes PostgreSQL 16 migration scripts, explains table locks and suggests staged deployments. The isolated experiment shows what happens to real SQL requests while DDL waits.

![Observed PostgreSQL blocking chain](docs/screenshots/queue.png)

## Start on Windows 11

Install Python 3.12 with pip on PATH, Node.js 22 or 24 with npm, and Docker Desktop with Linux containers and Compose v2. Allow space for the PostgreSQL image, dependencies and one million rows. First setup downloads open-source packages. No cloud credentials are required.

1. Extract the entire project to a writable local folder. Open Docker Desktop and wait for the engine.
2. Double-click **Start MigLint.cmd**. It creates a random sandbox password in .env, prepares .venv, installs the dashboard, builds it, starts Compose and waits for the services. Keep the console open.
3. Visit [the dashboard](http://127.0.0.1:3000) and [Swagger](http://127.0.0.1:8000/docs). Try the NOT NULL demo, then connect the sandbox under database settings.
4. Double-click **Stop MigLint.cmd** to stop the services while retaining data. Only run one launcher at a time.

The ports are 3000, 8000 and 55440 on loopback. The launcher checks Python, Node, npm and Docker. If blocked by Windows Application Control, use an approved installation. Never disable a security control. The build includes a pinned WebAssembly SWC fallback. Rebuild after changing frontend sources.

For a quick seed, create .env from .env.example, replace the password with random hex and set SEED_ROWS=10000 **before first startup**. Keep that password with the volume. Subsequent starts reuse it. Reset restores the demo constraint state and removes generated traffic rows. It does not reinitialize the volume or rewind identity values. To change dataset size use a separate Compose project and volume with the previous project stopped.

## Manual setup in PowerShell

Run from the extracted directory. The commands below expect a fresh folder. Skip the .env creation command if it already exists.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[test]"
"MIGLINT_PASSWORD=$([guid]::NewGuid().ToString('N'))" | Set-Content -Encoding ascii .env
$env:MIGLINT_PASSWORD=((Get-Content .env | Select-String '^MIGLINT_PASSWORD=').Line -split '=',2)[1]
docker compose --env-file .env -f simulator/docker-compose.yml up -d --wait
.\.venv\Scripts\python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

In a second terminal run the following.

```powershell
cd web
npm.cmd ci
npm.cmd run build
npm.cmd start
```

Stop manual servers with Ctrl+C. Run `docker compose --env-file .env -f simulator/docker-compose.yml stop` at the root. For static analysis alone omit the Docker and password steps. The analyzer and CLI work without a server connection.

## CLI and CI

```powershell
.\.venv\Scripts\miglint check examples/01_index.sql
.\.venv\Scripts\miglint check examples/03_null.sql --format json --fix
.\.venv\Scripts\miglint fix examples/04_check.sql
.\.venv\Scripts\miglint check examples/06_type.sql --database
```

Use the check command in CI, archive its JSON and propagate its exit code. Zero permits warnings, 1 signals an ERROR in the original SQL and 2 signals invalid SQL or usage. Fix prints a proposal and preserves the source. Review generated names, dependencies and data invariants. Run staged commands separately on a dedicated autocommit connection. Never wrap concurrent index builds in a transaction.

For enrichment set MIGLINT_DSN in the server or CLI environment to a PostgreSQL connection string using a restricted read-only role. Keep it out of version control. Use server DSN in the dashboard or --database in the CLI. The web selection is shared by local tabs. Catalog failures fall back to static analysis. Only the fixed sandbox experiment can execute DDL.

## Verification

With test extras installed, run from the root. For integration tests start only the seeded database, set MIGLINT_PASSWORD in this shell as above and leave the lab idle. The Chrome journey needs the API and UI running too.

```powershell
.\.venv\Scripts\python -m pytest tests/unit -q
$env:MIGLINT_TEST="1"
.\.venv\Scripts\python -m pytest -q -s
.\.venv\Scripts\python tests/browser.py
```

Chrome must be installed, or set BROWSER_CHANNEL=msedge. The browser test overwrites the demonstration screenshots. See [test evidence and limitations](docs/TEST_REPORT.md).

## Repository guide

| Path | Responsibility |
|---|---|
| engine/ | pglast AST, state, Pydantic models, ten rules, lock matrix, read-only psycopg enrichment, scores and proposals |
| api/ and cli/ | FastAPI REST and WebSocket routes served by Uvicorn, Typer and Rich console |
| simulator/ | Docker Compose, SQL seed, concurrent workers, catalog monitor |
| web/ | Next.js, TypeScript, Tailwind, Prism editor, word differences and live telemetry |
| tests/ and examples/ | Pytest fixtures, real PostgreSQL integration tests, Chrome journey and sample scripts |
| docs/ | [Architecture](docs/ARCHITECTURE.md), [DBMS notes](docs/DBMS_CONCEPTS.md), [demo](docs/DEMO_SCRIPT.md), [viva](docs/VIVA_QUESTIONS.md), [screenshots](docs/screenshots/) |

## Scope

Local, single-user teaching application. Keep the API on loopback. No authentication, arbitrary SQL execution endpoint or production migration runner. A clean report cannot prove availability. Dynamic SQL, function bodies, custom operator volatility, partition details, schema evolution across files and application dependencies need manual inspection. The analyzer assumes public for unqualified names. Scoring and scan predictions are estimates. See the architecture notes for specific limits.

