import psycopg
from pglast import parse_sql
from pglast.visitors import Visitor
from .parser import analyze, key
from .rules.constraints import proof
from .scorer import score


class Tables(Visitor):
    def visit_RangeVar(self, ancestors, node):
        self.names.add(key(node))

    def visit_DropStmt(self, ancestors, node):
        if node.removeType.name == "OBJECT_TABLE":
            for obj in node.objects:
                self.names.add(
                    (obj[-2].sval if len(obj) > 1 else "public", obj[-1].sval)
                )


def inspect_sql(sql, dsn):
    visitor = Tables()
    visitor.names = set()
    visitor(parse_sql(sql))
    if not dsn:
        return score(analyze(sql))
    data = {}
    try:
        with psycopg.connect(
            dsn,
            connect_timeout=3,
            options="-c default_transaction_read_only=on -c statement_timeout=3000 -c search_path=pg_catalog",
        ) as db:
            db.read_only = True
            for schema, name in sorted(visitor.names)[:100]:
                row = db.execute(
                    """SELECT c.oid,c.reltuples::bigint,pg_total_relation_size(c.oid),
                coalesce(seq_scan,0)+coalesce(idx_scan,0),
                coalesce(n_tup_ins,0)+coalesce(n_tup_upd,0)+coalesce(n_tup_del,0)
                FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                LEFT JOIN pg_stat_user_tables s ON s.relid=c.oid
                WHERE n.nspname=%s AND c.relname=%s AND c.relkind in ('r','p')""",
                    (schema, name),
                ).fetchone()
                if not row:
                    continue
                oid, rows, size, reads, writes = row
                types = dict(
                    db.execute(
                        "SELECT attname,format_type(atttypid,atttypmod) FROM pg_attribute WHERE attrelid=%s AND attnum>0 AND NOT attisdropped",
                        (oid,),
                    ).fetchall()
                )
                checks = {}
                constraints = {}
                for con, valid, expr, definition in db.execute(
                    "SELECT conname,convalidated,pg_get_expr(conbin,conrelid),pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid=%s",
                    (oid,),
                ):
                    constraints[con] = definition
                    if expr:
                        checks[con] = (
                            proof(
                                parse_sql("SELECT " + expr)[0].stmt.targetList[0].val
                            ),
                            valid,
                        )
                data[schema, name] = dict(
                    schema=schema,
                    name=name,
                    rows=rows,
                    bytes=size,
                    reads=reads,
                    writes=writes,
                    types=types,
                    checks=checks,
                    constraints=constraints,
                )
    except Exception:
        result = score(analyze(sql))
        result.notes.append("Catalog unavailable. Using static analysis.")
        return result
    return score(analyze(sql, data))
