from engine.parser import analyze
from engine.rewriter import propose
from engine.locks import impact, MODES
from cli.main import app
from typer.testing import CliRunner
import json, pytest


def test_matrix():
    for i, row in enumerate(
        ["8", "78", "5678", "45678", "34678", "345678", "2345678", "12345678"], 1
    ):
        assert impact(i)["conflicts"] == [MODES[int(j) - 1] for j in row]


@pytest.mark.parametrize(
    "sql,token",
    [
        ('CREATE INDEX i ON "s"."T"(a)', "CONCURRENTLY"),
        ("ALTER TABLE t ADD CHECK(x>0)", "NOT VALID"),
        ("ALTER TABLE t ADD FOREIGN KEY(x) REFERENCES r(id)", "VALIDATE CONSTRAINT"),
        ("ALTER TABLE t ALTER x SET NOT NULL", "DROP CONSTRAINT"),
    ],
)
def test_fix(sql, token):
    sql += "; SELECT 42;"
    result = propose(sql, analyze(sql)).proposal
    assert token in result and "SELECT 42" in result
    assert not [f for f in analyze(result).findings if f.severity != "INFO"]


def test_cli():
    r = CliRunner().invoke(
        app, ["check", "examples/03_null.sql", "--format", "json", "--fix"]
    )
    assert r.exit_code == 1 and json.loads(r.stdout)["proposal"]
