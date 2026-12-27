from pglast import ast
from pglast.visitors import Visitor
import re


class Defaults(Visitor):
    volatile = False
    unknown = False

    def visit_FuncCall(self, ancestors, node):
        name = ".".join(x.sval for x in node.funcname).removeprefix("pg_catalog.")
        if name in (
            "random",
            "clock_timestamp",
            "nextval",
            "gen_random_uuid",
            "uuid_generate_v4",
            "timeofday",
            "setval",
        ):
            self.volatile = True
        elif name not in ("now", "transaction_timestamp", "statement_timestamp"):
            self.unknown = True


def column(cmd, meta, emit):
    d = cmd.def_
    if cmd.subtype.name == "AT_AlterColumnType":
        old = meta.get("types", {}).get(cmd.name, "")
        target = ".".join(x.sval for x in d.typeName.names).removeprefix("pg_catalog.")
        width = re.fullmatch(r"character varying(?:\((\d+)\))?", old)
        if width and not d.raw_default and not d.typeName.arrayBounds:
            mods = d.typeName.typmods
            if target == "text" or (
                target == "varchar"
                and (
                    not mods
                    or (
                        width[1]
                        and getattr(getattr(mods[0], "val", None), "ival", 0)
                        >= int(width[1])
                    )
                )
            ):
                return
        known = old == "integer" and target == "int8"
        emit(
            5,
            8,
            cmd.name,
            "Yes" if known else "Possible",
            "Yes" if known else "Possible",
            limit="Check USING, casts, typmods, indexes and dependencies.",
        )
    if cmd.subtype.name == "AT_AddColumn":
        for con in d.constraints or ():
            if con.contype.name == "CONSTR_DEFAULT":
                v = Defaults()
                v(con.raw_expr)
                if v.volatile or v.unknown:
                    work = "Yes" if v.volatile else "Possible"
                    emit(
                        6,
                        8,
                        d.colname,
                        work,
                        work,
                        limit=(
                            ""
                            if v.volatile
                            else "Unknown function volatility. Verify pg_proc."
                        ),
                        info=not v.volatile,
                    )
