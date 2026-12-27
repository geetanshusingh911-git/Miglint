# Viva questions and answers

1. **What problem does MigLint solve?** It identifies PostgreSQL migration patterns that can block traffic, fail at execution or break callers.
2. **What is DDL?** SQL that defines or changes database objects, such as CREATE INDEX and ALTER TABLE.
3. **Why use pglast?** It exposes PostgreSQL grammar nodes, including quoted identifiers and multiple subcommands.
4. **Does parsing prove a migration will succeed?** No. Objects, permissions, data values and transaction restrictions also matter.
5. **Why track BEGIN?** Operations such as CREATE INDEX CONCURRENTLY cannot execute inside an explicit transaction.
6. **What does COMMIT do?** It makes the transaction durable under normal settings and releases transaction locks.
7. **What is SET LOCAL?** A temporary setting limited to the current transaction.
8. **What does lock_timeout zero mean?** No lock-wait time limit from that setting.
9. **Why choose five seconds?** It is this project's review threshold. Each deployment should choose its own wait budget.
10. **Which table lock does SELECT take?** Ordinary SELECT takes ACCESS SHARE on referenced tables.
11. **Which lock do writes take?** Ordinary INSERT, UPDATE and DELETE take ROW EXCLUSIVE on their target.
12. **What blocks ordinary reads directly?** ACCESS EXCLUSIVE conflicts with ACCESS SHARE.
13. **What is indirect blocking?** An earlier waiting request can prevent a later incompatible request from being granted.
14. **Is a queue a deadlock?** A queue may resolve normally. A deadlock has a cycle of dependencies requiring intervention.
15. **How does the simulator find blockers?** It calls pg_blocking_pids and relates PIDs to pg_stat_activity and pg_locks.
16. **Why can blocked counts be low?** The monitor samples periodically and the pool limits outstanding requests.
17. **Why use a bounded pool?** It limits resource usage and avoids creating an unlimited number of waiting sessions.
18. **Why does a regular index block writers?** Its SHARE lock conflicts with ROW EXCLUSIVE.
19. **What is the cost of concurrent indexing?** Extra scans, waits and potential invalid indexes after failure.
20. **What does NOT VALID skip?** Initial checking of historical rows. New changes still face the constraint.
21. **Why validate separately?** Committing the first step releases its stronger lock before the scan starts.
22. **Can the final NOT NULL skip scanning?** Yes, when an applicable validated check proves non-nullness and remains in place.
23. **Why inspect the parent of a foreign key?** Adding the key can block writes on the referenced table too.
24. **What distinguishes a rewrite from a scan?** A rewrite replaces physical row storage. A scan inspects rows.
25. **Why flag random() defaults?** Existing rows may require individually evaluated values and new physical storage.
26. **Why can widening varchar be cheaper?** Some compatible widenings reuse the existing representation.
27. **What does reltuples measure?** An estimate of live rows, possibly stale or unknown.
28. **Are cumulative scans QPS?** No. A rate needs a change over a measured time interval. Scans also differ from queries.
29. **What is the large-table rewrite score for ACCESS EXCLUSIVE?** The raw result is (70 + 30) × 1.2, capped at 100.
30. **Why avoid automatic type swaps?** Correct casts, keys, dependencies and client compatibility require application knowledge.
31. **How is the production connection protected?** Catalog reads use a read-only connection and fixed parameterized queries. The simulator has separate, fixed local connection details.
32. **What is the most important experimental limitation?** The controlled workload demonstrates causality. Its timings cannot predict production performance.

