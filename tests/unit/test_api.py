from fastapi.testclient import TestClient
from api.main import app
from engine.scorer import score
from engine.parser import analyze
import pytest


def test_api():
    with TestClient(app) as c:
        assert c.post("/api/analyze", json={"sql": "alter table"}).status_code == 422
        assert (
            c.post("/api/rewrite", json={"sql": "create index i on t(x)"})
            .json()["proposal"]
            .startswith("CREATE INDEX CONCURRENTLY")
        )
        assert len(c.get("/api/locks/matrix").json()) == 8
        assert c.post("/api/analyze", json={"sql": "x" * 100001}).status_code == 422


@pytest.mark.parametrize(
    "rows,size,expected",
    [
        (9999, 1, 30),
        (10000, 1, 80),
        (1, 10 * 2**20, 80),
        (1000000, 1, 80),
        (1000001, 1, 100),
        (10, 501 * 2**20, 100),
    ],
)
def test_score(rows, size, expected):
    assert (
        score(
            analyze(
                "alter table t add x float default random()",
                {("public", "t"): dict(rows=rows, bytes=size)},
            )
        ).score
        == expected
    )
