from engine.parser import analyze
from engine.rewriter import propose


def test_settings_and_positions():
    sql = "-- 東京🐘\nBEGIN; SET statement_timeout='1min'; SET LOCAL lock_timeout='3s'; ALTER TABLE t ADD a int; COMMIT; ALTER TABLE t ADD b int;"
    r = analyze(sql)
    assert len(r.findings) == 1
    assert sql[r.findings[0].start :].startswith("ALTER TABLE t ADD b")
    assert r.operations[-1]["settings"] == {"statement_timeout": 60000}


def test_proof_dropped_in_command():
    sql = "ALTER TABLE t ALTER x SET NOT NULL, DROP CONSTRAINT nn"
    r = analyze(sql, {("public", "t"): {"checks": {"nn": ("x", True)}}})
    assert "PG003" in [f.rule for f in r.findings]


def test_foreign_not_valid():
    r = analyze("ALTER TABLE t ADD FOREIGN KEY(x) REFERENCES r(id) NOT VALID")
    assert not r.findings
    assert [op["lock"] for op in r.operations] == ["SHARE ROW EXCLUSIVE"] * 2


def test_playbook():
    sql = "ALTER TABLE t ALTER x TYPE integer USING x::integer"
    r = propose(sql, analyze(sql))
    assert r.review and not r.proposal and "10,000" in r.notes[0]


def test_savepoint():
    r = analyze(
        "BEGIN; SAVEPOINT s; SET LOCAL lock_timeout=1; ROLLBACK TO s; TRUNCATE t; COMMIT"
    )
    assert r.findings[0].rule == "PG007"


def test_new_fk():
    r = analyze(
        "CREATE TABLE n(x int); ALTER TABLE n ADD FOREIGN KEY(x) REFERENCES orders(id)"
    )
    assert r.findings[0].table == "orders"


def test_no_proof_until_validated():
    r = analyze(
        "ALTER TABLE t ADD CONSTRAINT c CHECK (x IS NOT NULL) NOT VALID; ALTER TABLE t ALTER x SET NOT NULL"
    )
    assert any(f.rule == "PG003" for f in r.findings)


def test_quoted_rewrite():
    sql = 'ALTER TABLE "My.Schema"."T" ALTER COLUMN "a""b" SET NOT NULL;'
    r = propose(sql, analyze(sql))
    assert '"a""b"' in r.proposal and '"My.Schema"."T"' in r.proposal
