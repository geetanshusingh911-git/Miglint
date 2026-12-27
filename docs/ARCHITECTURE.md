# Architecture and decisions

## SQL path

CLI or dashboard → engine.parser.analyze → MigrationContext and rule modules → Report → optional proposal. The browser uses /api/analyze and /api/rewrite. CLI check and fix call the same Python implementation. engine has no dependency on the server or UI.

pglast 6 reads the PostgreSQL 16 parse tree. Each RawStmt offset indexes the original string. The UI converts Python character positions to JavaScript UTF-16 offsets. Leading comments may be included. A transaction snapshots session settings, new tables and proof state. COMMIT releases local overrides. ROLLBACK restores the snapshot. Savepoints support simple rollback-to patterns. Explicit boundaries matter because the file alone cannot reveal how a migration framework wraps it.

The rule modules handle indexes (PG001–2), validated proofs and foreign keys (PG003–4), conversion and default work (PG005–6), lock wait limits, removal, repeated ALTER and explicit locks (PG007–10). The strongest modeled lock applies to a multi-command ALTER. The referenced FK table has its own lock entry. Simple validated CHECK (x IS NOT NULL) proofs suppress PG003, including earlier validation steps. Only observed widening cases skip PG005. Unknown functions receive an informational review finding. A timeout of zero disables the wait bound.

PG010 suppression applies only to the next LOCK statement with a reason in a leading comment. Independent timeout warnings still apply.

```sql
BEGIN;
-- miglint:ignore PG010 nightly reconciliation requires stable writes
LOCK TABLE orders IN SHARE MODE;
COMMIT;
```

## Metadata and risk

The catalog visitor collects up to 100 distinct relations. A read-only connection queries pg_class and pg_namespace by name, pg_stat_user_tables for cumulative scans and tuple writes, pg_attribute for types and pg_constraint for definitions and validation. No user SQL enters a database cursor. Row estimates can be stale. A negative estimate or missing relation leaves the score blank.

For the eight lock modes in PostgreSQL order the weights are 1, 3, 5, 10, 40, 50, 60 and 70. The first three and EXCLUSIVE are project extensions. Add 30 only for a predicted full rewrite. Multiply by 1.2 above one million estimated rows or above 500 MiB, by 0.3 below both 10,000 rows and 10 MiB, otherwise by 0.8. Exact boundaries use the middle band unless another dimension forces the large band. Round to the nearest integer with ties to even and cap at 100. Overall risk is the maximum scored finding. Unscored findings still require review. Severity remains independent. No rate is inferred from cumulative counters.

## Rewrite policy

pglast deparses just the target statement. Replacements run from the last offset backwards and the resulting script is reparsed. An index becomes concurrent. A constraint is installed without validating historical data and validated after commit. For SET NOT NULL a temporary check supplies the proof and is removed at the end. Generated names use a statement and offset digest with collision checks against visible names. Confirm catalog changes and names again before deployment. The proposal may normalize formatting and remove comments within a changed statement. Preserve the original file. Transaction-bound and multi-action changes require review. PG005 supplies a deployment playbook. The system cannot infer a correct conversion or application cutover.

## Experiment

Only localhost port 55440, database miglint_lab, PostgreSQL major 16 and the marker relation are accepted. The run uses a session advisory lock and dedicated autocommit connections. A starts a count and sleep. The controller observes its granted lock before scheduling B after about one second. A four-connection pool alternates SELECT and INSERT roughly every 250 ms when capacity exists. The control connection samples relation locks and blocker PIDs about every 100 ms. Only completed query round trips enter the latency series. A blocked count represents distinct application operations observed waiting. Very short waits can be missed. Counts depend on pool saturation.

The safer run uses the generated SQL and retries a timed-out step once after the reader finishes. Stop signals the scheduler, cancels active SQL via the control session and waits for workers. Cleanup drops the demo constraint, restores nullability and removes inserted rows. A WebSocket attaches to the run ID. Closing a tab detaches its viewer. The bounded experiment continues until completion or explicit stop. Comparisons live in page memory.

## Interpretation limits

The raw grammar cannot resolve catalog names, data violations, overloads or all runtime errors. The model covers the ten target patterns, not every PostgreSQL utility statement. It assumes built-in function names, simple casts and ordinary tables. Complex savepoint reuse, altered search paths, cascading dependencies, nested inheritance, new tables receiving traffic after commit, and metadata invalidated by earlier DDL need manual review. The default ALTER estimate is conservatively ACCESS EXCLUSIVE outside the modeled exceptions. DROP INDEX names an index, so inspect its parent relation. A queued request delays later conflicting operations, not necessarily all users. The blueprint's illustrative flat latency is not an invariant.

