import os, pytest, psycopg
from engine.parser import analyze
from engine.rewriter import propose
from simulator.runner import connect
from pglast import split

pytestmark = pytest.mark.skipif(
    not os.getenv("MIGLINT_TEST"), reason="Dedicated sandbox only"
)


def test_executed_rewrites():
    with connect() as db:
        db.execute("CREATE TABLE miglint_fixture_ddl(x int)")
        try:
            with pytest.raises(psycopg.errors.ActiveSqlTransaction):
                with db.transaction():
                    db.execute(
                        "CREATE INDEX CONCURRENTLY ix_ml ON miglint_fixture_ddl(x)"
                    )
            for sql in [
                "CREATE INDEX ix_ml ON miglint_fixture_ddl(x)",
                "ALTER TABLE miglint_fixture_ddl ADD CHECK(x>0)",
                "ALTER TABLE miglint_fixture_ddl ADD FOREIGN KEY(x) REFERENCES users(id)",
            ]:
                for step in split(propose(sql, analyze(sql)).proposal):
                    db.execute(step)
            assert db.execute(
                "select count(*) from pg_constraint where conrelid='miglint_fixture_ddl'::regclass and convalidated"
            ).fetchone() == (2,)
            with pytest.raises(psycopg.errors.CheckViolation):
                db.execute("insert into miglint_fixture_ddl values(-1)")
        finally:
            db.execute("DROP TABLE miglint_fixture_ddl")
