from pglast import ast


def proof(expr):
    if (
        isinstance(expr, ast.NullTest)
        and expr.nulltesttype.name == "IS_NOT_NULL"
        and isinstance(expr.arg, ast.ColumnRef)
    ):
        return expr.arg.fields[-1].sval


def lock(cmd):
    if cmd.subtype.name in (
        "AT_ValidateConstraint",
        "AT_SetStatistics",
        "AT_ClusterOn",
        "AT_DropCluster",
        "AT_SetOptions",
        "AT_ResetOptions",
    ):
        return 4
    if (
        cmd.subtype.name == "AT_AddConstraint"
        and cmd.def_.contype.name == "CONSTR_FOREIGN"
    ):
        return 6
    return 8


def constraint(cmd, checks, emit, auto):
    kind = cmd.subtype.name
    d = cmd.def_
    if kind == "AT_SetNotNull" and (cmd.name, True) not in checks.values():
        emit(
            3,
            8,
            cmd.name,
            "Possible",
            auto=auto,
            limit="Only simple validated IS NOT NULL proofs recognized.",
        )
    elif kind == "AT_AddConstraint":
        if d.contype.name == "CONSTR_CHECK":
            checks[d.conname or id(d)] = (proof(d.raw_expr), not d.skip_validation)
        if not d.skip_validation and d.contype.name in (
            "CONSTR_CHECK",
            "CONSTR_FOREIGN",
        ):
            emit(
                4,
                lock(cmd),
                d.fk_attrs[0].sval if d.fk_attrs else proof(d.raw_expr),
                "Validation",
                auto=auto,
            )
    elif kind == "AT_ValidateConstraint" and cmd.name in checks:
        checks[cmd.name] = (checks[cmd.name][0], True)
    elif kind == "AT_DropConstraint":
        checks.pop(cmd.name, None)
