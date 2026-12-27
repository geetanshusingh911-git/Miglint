# Verification report

Windows x64 · Python 3.12.10 · Node 24.15.0 · PostgreSQL 16.16 · Next.js 16.5.3 · Chrome 159

## Results

| Check | Expected | Observed |
|---|---|---|
| pytest -q -s | Rule, CLI, API, catalog, DDL, matrix and concurrency assertions hold | **58 passed, 0 failed, 0 skipped** in 24.69 s. 52 unit/API cases and six live integration cases |
| Clean editable install with test extras | Dependencies resolve and CLI entry point installs | Succeeded in a fresh venv. 52 unit tests passed again with two upstream deprecation warnings |
| SQL fixtures | Every rule, safe examples, syntax errors and session changes | 30 fixture cases passed. Additional tests cover identifiers, proof removal, savepoints, scoring and rewrite syntax |
| CLI | Text proposal and parseable JSON, error exit for original PG003 | Concurrent index printed, JSON parsed, exit 1 asserted |
| Live compatibility | All ordered held/requested lock pairs agree with the matrix | 64 of 64 matched using independent transactions and NOWAIT |
| Catalog and rewrites | Validated proof suppresses PG003. Generated DDL executes | Passed. Concurrent index inside a transaction rejected. Concurrent build outside succeeded. CHECK and FK validated and invalid insert rejected |
| Stop and cleanup | Active run ends, workers disconnect | Stopped around 1.53 s and checked pg_stat_activity. Subsequent runs completed |
| Production web build | Webpack compilation, TypeScript and static generation | Passed twice with WebAssembly SWC |
| Browser | Chrome submits malformed and valid SQL, checks index finding and rewrite, loads NOT NULL example, connects catalog, opens matrix, sees chain, both commits and reset | Passed, including a repeat against the clean Python installation. Five PNGs saved |
| Compose | Configuration parses, engine launches and initializes | Configuration passed. Engine unavailable. Container launch and psql initialization unverified |

## Measurements

Each run used a disposable PostgreSQL 16.16 server from the Windows x64 embedded-postgres binary distribution, bound to loopback in its own data directory. The seed SQL ran via psycopg with the row count supplied directly in place of the psql variable. The marker query returned 1,000,000 rows as the dataset size. The same server, schema, credentials, monitor and workers served the HTTP and WebSocket tests. The database was stopped after testing.

| Run | Mean ms | Peak ms | Sampled blocked queries | Successful | Failed | Lock timeouts | Migration |
|---|---:|---:|---:|---:|---:|---:|---|
| Integration unsafe | 2729.73 | 7191.13 | 4 | 10 | 0 | 0 | Committed |
| Integration rewrite | 178.64 | 1795.58 | 4 | 32 | 0 | 1 | Committed |
| Chrome unsafe | 2462.26 | 7112.72 | 4 | 11 | 0 | 0 | Committed |
| Chrome rewrite | 217.11 | 2014.67 | 4 | 31 | 0 | 1 | Committed |

The queue was real. The first rewrite step waited and timed out before retrying. This contradicts a guaranteed flat 2 ms or zero-wait interpretation of the blueprint. The pool stops issuing requests when all four clients are busy. These are completed-query latencies under backpressure. They omit unsent requests. The experiment is evidence of blocking, not a throughput benchmark or downtime forecast.

## Issues and scope

Early integration attempts encountered Windows memory exhaustion and PostgreSQL recovery during concurrency. The spare cluster and stalled Docker start were stopped. The workload uses four traffic clients and cancellation through the existing control connection. The first Chrome assertion expired before the eight-second reader finished. The browser test now allows 30 seconds and waits for measured states. Native SWC was blocked by Application Control. The installed WASM package and explicit path solved the build without changing Windows policy.

Docker Desktop's Linux engine pipe remained unavailable. The complete Start/Stop .cmd sequence, first-volume seed, optional 10,000-row mode, remote read-only role, clipboard/download, other browsers and production-scale performance remain unverified. No production database was touched. The pinned FastAPI stack emitted warnings about OpenTelemetry imports and TestClient httpx compatibility during the fresh unit run.

[Overview](screenshots/overview.png) · [Rewrite](screenshots/rewrite.png) · [Matrix](screenshots/matrix.png) · [Observed chain](screenshots/queue.png) · [Comparison](screenshots/comparison.png)

