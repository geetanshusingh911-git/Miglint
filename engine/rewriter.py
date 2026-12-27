from hashlib import sha256
from pglast import parse_sql
from pglast.stream import RawStream
from .parser import quote

PLAYBOOK = """Deployment 1 • Inventory keys, casts, defaults, indexes and dependents. Add a nullable shadow column. Test a conversion and dual-write trigger with both app versions.
Deployment 2 • Backfill by stable primary key in committed batches of 10,000. Throttle for WAL and replication lag. Compare converted values with IS DISTINCT FROM and reconcile concurrent writes.
Deployment 3 • Switch compatible clients. SET LOCAL lock_timeout='2s' in a short transaction for the atomic rename and dependency swap (ACCESS EXCLUSIVE). Retain rollback data, then retire the trigger and old column after verification."""


def propose(sql, report):
    result = sql
    used = set()
    for f in reversed(report.findings):
        if f.rule == "PG005":
            report.notes.append(PLAYBOOK)
        if not f.automatic:
            if f.rule != "PG007" and f.severity != "INFO":
                report.review = True
            continue
        n = parse_sql(f.statement)[0].stmt
        if f.rule == "PG001":
            n.concurrent = True
            replacement = RawStream()(n)
            report.notes.append(
                "Run CONCURRENTLY alone outside BEGIN. SHARE UPDATE EXCLUSIVE permits writes. Check invalid indexes after failure and partition support."
            )
        else:
            seed = (f.statement + str(f.start)).encode()
            name = "ml_" + sha256(seed).hexdigest()[:16]
            known = set((f.metadata or {}).get("constraints", []))
            while name in used or name in sql or name in known:
                name = "ml_" + sha256(name.encode()).hexdigest()[:16]
            used.add(name)
            base = "ALTER TABLE " + f.table
            if f.rule == "PG003":
                add = f"{base} ADD CONSTRAINT {quote(name)} CHECK ({quote(f.column)} IS NOT NULL) NOT VALID"
            else:
                d = n.cmds[0].def_
                name = d.conname or name
                d.conname = name
                d.skip_validation = True
                d.initially_valid = False
                add = RawStream()(n)
                if not add.endswith("NOT VALID"):
                    add += " NOT VALID"
            parts = [
                "SET lock_timeout = '2s'",
                add,
                f"{base} VALIDATE CONSTRAINT {quote(name)}",
            ]
            if f.rule == "PG003":
                parts.extend([RawStream()(n), f"{base} DROP CONSTRAINT {quote(name)}"])
            replacement = ";\n".join(parts)
            report.notes.append(
                "Run each statement separately in autocommit on a dedicated session. The 2s setting persists. ADD enforces new writes under a brief strong lock. VALIDATE scans under SHARE UPDATE EXCLUSIVE and may fail on NULLs or violations. Final SET and cleanup still need ACCESS EXCLUSIVE. Verify names before running."
            )
        result = result[: f.start] + replacement + result[f.end :]
    if result == sql or any(
        f.rule == "PG007"
        and not any(g.start == f.start and g.automatic for g in report.findings)
        for f in report.findings
    ):
        report.review = True
    if result != sql:
        parse_sql(result)
        report.proposal = result
    else:
        report.notes.append(
            "No automatic changes. Follow finding guidance. Move transaction-bound steps into separate deployments where safe."
        )
    return report
