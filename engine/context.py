import re
from copy import deepcopy


def milliseconds(value):
    m = re.fullmatch(r"([\d]+(?:\.\d+)?)\s*(us|ms|s|min|h|d)?", value.strip())
    if m:
        return (
            float(m[1])
            * {
                None: 1,
                "us": 0.001,
                "ms": 1,
                "s": 1000,
                "min": 60000,
                "h": 3600000,
                "d": 86400000,
            }[m[2]]
        )


class MigrationContext:
    def __init__(self):
        self.transaction = False
        self.session = {}
        self.current = {}
        self.new = set()
        self.alters = set()
        self.proofs = {}
        self.saved = None
        self.points = {}

    def snapshot(self):
        return deepcopy(
            (self.session, self.current, self.new, self.alters, self.proofs)
        )

    def boundary(self, node):
        kind = node.kind.name.removeprefix("TRANS_STMT_")
        if kind == "SAVEPOINT":
            self.points[node.savepoint_name] = self.snapshot()
        elif kind == "ROLLBACK_TO":
            key = node.savepoint_name
            if key in self.points:
                self.session, self.current, self.new, self.alters, self.proofs = (
                    deepcopy(self.points[key])
                )
        elif kind in ("BEGIN", "START") and not self.transaction:
            self.saved = self.snapshot()
            self.transaction = True
        elif kind in ("COMMIT", "ROLLBACK"):
            if kind == "ROLLBACK" and self.saved:
                self.session, self.current, self.new, self.alters, self.proofs = (
                    self.saved
                )
            self.current = self.session.copy()
            self.alters.clear()
            self.points.clear()
            self.transaction = node.chain
            self.saved = self.snapshot() if self.transaction else None

    def setting(self, node):
        if node.is_local and not self.transaction:
            return
        if node.kind.name == "VAR_RESET_ALL":
            self.current.clear()
            self.session.clear()
        elif node.name in ("lock_timeout", "statement_timeout"):
            value = None
            if node.args:
                arg = node.args[0].val
                value = milliseconds(
                    str(getattr(arg, "sval", getattr(arg, "ival", "")))
                )
            self.current[node.name] = value
            if not node.is_local:
                self.session[node.name] = value
