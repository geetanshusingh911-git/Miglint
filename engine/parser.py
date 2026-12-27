import re
from pglast import ast, parse_sql
from pglast.stream import RawStream
from .models import Report, Finding
from .context import MigrationContext
from .locks import impact
from .rules.session import RULES, timeout
from .rules.indexes import index
from .rules.constraints import constraint, lock
from .rules.columns import column


def quote(s):
    return '"' + s.replace('"', '""') + '"'


def key(r):
    return (r.schemaname or "public", r.relname)


def analyze(sql, catalog=None):
    ctx = MigrationContext()
    out = Report(
        findings=[], operations=[], mode="Catalog" if catalog is not None else "Offline"
    )
    for raw in parse_sql(sql):
        n = raw.stmt
        start = raw.stmt_location
        end = start + raw.stmt_len if raw.stmt_len else len(sql)
        source = sql[start:end]
        start += len(source) - len(source.lstrip())
        source = source.strip()
        if isinstance(n, ast.TransactionStmt):
            ctx.boundary(n)
            continue
        if isinstance(n, ast.VariableSetStmt):
            ctx.setting(n)
            continue
        if isinstance(n, ast.CreateStmt):
            if not n.if_not_exists:
                ctx.new.add(key(n.relation))
            continue
        relations = []
        if isinstance(n, (ast.LockStmt, ast.TruncateStmt)):
            relations = n.relations
        elif isinstance(n, ast.DropStmt):
            if n.removeType.name not in (
                "OBJECT_TABLE",
                "OBJECT_INDEX",
                "OBJECT_VIEW",
                "OBJECT_MATVIEW",
                "OBJECT_FOREIGN_TABLE",
            ):
                continue
            relations = [
                ast.RangeVar(
                    relname=o[-1].sval, schemaname=o[-2].sval if len(o) > 1 else None
                )
                for o in n.objects
            ]
        elif (
            isinstance(n, (ast.IndexStmt, ast.AlterTableStmt, ast.RenameStmt))
            and n.relation
        ):
            relations = [n.relation]
        for rel in relations:
            k = key(rel)
            fresh = k in ctx.new
            table = RawStream()(rel)
            meta = (catalog or {}).get(k) if not fresh else None
            mode = 8
            if isinstance(n, ast.LockStmt):
                mode = int(n.mode)
            elif isinstance(n, ast.IndexStmt):
                mode = 4 if n.concurrent else 5
            elif isinstance(n, ast.AlterTableStmt):
                mode = max(map(lock, n.cmds))
            elif isinstance(n, ast.DropStmt) and n.concurrent:
                mode = 4
            op = dict(
                table=table,
                start=start,
                statement=source,
                new=fresh,
                settings=ctx.current.copy(),
                **impact(mode),
            )
            out.operations.append(op)

            def emit(
                num,
                m,
                col=None,
                scan="No additional",
                rewrite="No",
                auto=False,
                limit="",
                info=False,
                target=None,
            ):
                hazard, mitigation = RULES[num - 1]
                out.findings.append(
                    Finding(
                        rule=f"PG{num:03}",
                        severity=(
                            "INFO"
                            if info
                            else "ERROR" if num in (2, 3, 5, 6, 8) else "WARNING"
                        ),
                        statement=source,
                        start=start,
                        end=end,
                        line=sql.count("\n", 0, start) + 1,
                        table=target or table,
                        column=col,
                        **impact(m if target else mode),
                        scan=scan,
                        rewrite=rewrite,
                        hazard=hazard,
                        mitigation=mitigation,
                        limitation=limit,
                        automatic=auto,
                        transaction=ctx.transaction,
                        metadata=(
                            (catalog or {}).get(key(d.pktable)) if target else meta
                        ),
                    )
                )

            if isinstance(n, ast.IndexStmt):
                index(n, ctx, fresh, emit)
            elif isinstance(n, ast.LockStmt):
                if not re.match(r"^--\s*miglint:ignore PG010\s+[^\s].*\n", source):
                    emit(10, mode)
            elif isinstance(n, ast.DropStmt):
                emit(
                    8,
                    mode,
                    limit="For DROP INDEX the name is the index. Verify parent table locks.",
                )
                ctx.new.discard(k)
                ctx.proofs.pop(k, None)
            elif isinstance(n, ast.AlterTableStmt):
                checks = ctx.proofs.setdefault(k, dict((meta or {}).get("checks", {})))
                if ctx.transaction and k in ctx.alters and not fresh:
                    emit(9, mode)
                if ctx.transaction:
                    ctx.alters.add(k)
                for item in n.cmds:
                    if item.subtype.name == "AT_DropConstraint":
                        checks.pop(item.name, None)
                for cmd in n.cmds:
                    d = cmd.def_
                    if cmd.subtype.name == "AT_DropColumn":
                        emit(8, 8, cmd.name)
                    if not fresh:
                        constraint(
                            cmd,
                            checks,
                            emit,
                            len(n.cmds) == 1
                            and not ctx.transaction
                            and not n.missing_ok,
                        )
                        column(cmd, meta or {}, emit)
                    if cmd.subtype.name == "AT_AddConstraint" and d.pktable:
                        ref = RawStream()(d.pktable)
                        out.operations.append(
                            dict(table=ref, statement=source, start=start, **impact(6))
                        )
                        if not d.skip_validation and key(d.pktable) not in ctx.new:
                            emit(
                                4,
                                6,
                                limit="Referenced relation. NOT VALID still takes this lock.",
                                target=ref,
                                info=True,
                            )
            if not fresh:
                timeout(ctx, mode, emit)
            related = [f for f in out.findings if f.start == start and f.table == table]
            op["scan"] = (
                "Index build"
                if isinstance(n, ast.IndexStmt)
                else (
                    "Validation"
                    if isinstance(n, ast.AlterTableStmt)
                    and any(c.subtype.name == "AT_ValidateConstraint" for c in n.cmds)
                    else next(
                        (f.scan for f in related if f.scan != "No additional"),
                        "None predicted",
                    )
                )
            )
            op["rewrite"] = next(
                (f.rewrite for f in related if f.rewrite != "No"), "None predicted"
            )
    return out
