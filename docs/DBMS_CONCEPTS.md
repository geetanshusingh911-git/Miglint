# DBMS concepts in MigLint

## Why a schema change affects traffic

DDL changes database structure. ALTER TABLE orders ALTER COLUMN user_id SET NOT NULL changes the guarantees every future row must satisfy. Before accepting that change PostgreSQL must establish that old rows also comply. A table scan visits rows to check a condition. A rewrite builds new physical row storage and may rebuild indexes. Reading a million tuples costs time even when none changes. Rewriting also needs temporary space and generates write-ahead log traffic.

## Transactions and concurrency

A transaction makes related changes atomic. COMMIT publishes them and ROLLBACK discards them. A transaction can retain a table lock long after the SQL statement completes. This explains PG009 and why MigLint does not blindly merge stages into one transaction. SET LOCAL expires at transaction end. A normal SET can persist after commit. lock_timeout limits individual lock waits while statement_timeout bounds the statement as a whole.

Multiversion concurrency control lets a reader see an appropriate row version while another session updates data. It cannot make every structural change safe during a read. A table lock protects the relation. Ordinary SELECT needs ACCESS SHARE. INSERT, UPDATE and DELETE take ROW EXCLUSIVE on the target relation. The lock names containing ROW are still table-level modes here. The matrix in engine/locks.py compares modes held by different transactions. X means a wait is necessary unless the operation fails or times out.

## Why the queue grows

1. A reads orders and sleeps while retaining ACCESS SHARE.
2. B requests ACCESS EXCLUSIVE for the nullability change. It conflicts with A and waits.
3. A later SELECT from C is compatible with A. Granting it would jump ahead of B, whose requested mode conflicts with C. C can therefore wait for B even while B holds no exclusive lock.

Look at the blocker PIDs on the simulator page. The link from A to B is caused by a granted lock. The link from B to C can be caused by the earlier queued request. A SHARE request for a standard index does not block an ordinary SELECT by itself. This is why the blueprint's broad outage statement depends on the requested lock and queue order.

## Indexes, constraints and phased changes

An index is an auxiliary search structure. A regular CREATE INDEX takes SHARE and allows ordinary reads but blocks writes. CONCURRENTLY allows writes during construction and does extra work across transactions. It cannot run inside an explicit transaction. Check for an invalid index after failure.

CHECK verifies a predicate. A foreign key ensures referenced values have matching parent keys. An immediate foreign key can require SHARE ROW EXCLUSIVE on both relations. NOT VALID skips the historical check while enforcing new changes. Validation scans under SHARE UPDATE EXCLUSIVE on the altered table. Foreign key validation also accesses the referenced table. This is compatible with ordinary reads and writes but can conflict with other maintenance.

A validated CHECK (user_id IS NOT NULL) can establish the proof for SET NOT NULL. Keep the proof until that command completes. The final change still takes ACCESS EXCLUSIVE. The safer experiment allows two seconds for lock acquisition and can block requests before retrying. Validation will fail if existing rows violate the invariant.

Expand and contract makes both representations available during a deployment. For a type change, add a second column, write both, backfill small batches, compare values and migrate readers. Swap names only after compatibility checks. Remove the old column after the rollback window. A volatile expression such as random() can require a new value for every old row. Constant defaults often avoid this work.

## Catalog evidence

pg_class and pg_namespace identify a relation and estimate its population. pg_attribute records column types. pg_constraint records rules and validation. pg_stat_user_tables reports cumulative activity since statistics reset. A query rate would require at least two timed observations and attention to resets. pg_locks describes requests, pg_stat_activity describes sessions, and pg_blocking_pids identifies blockers. The monitoring query filters to the sandbox and orders relation.

## PostgreSQL 16 references

See [explicit locking and Table 13.2](https://www.postgresql.org/docs/16/explicit-locking.html), [ALTER TABLE](https://www.postgresql.org/docs/16/sql-altertable.html), [CREATE INDEX](https://www.postgresql.org/docs/16/sql-createindex.html) and [session information functions](https://www.postgresql.org/docs/16/functions-info.html).

