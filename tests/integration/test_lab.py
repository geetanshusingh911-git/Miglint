import os, pytest, psycopg, time
from api.main import app
from fastapi.testclient import TestClient
from simulator.runner import connect, SQL, SAFE
from engine.locks import MODES, impact
from pglast import split

pytestmark = pytest.mark.skipif(
    not os.getenv("MIGLINT_TEST"), reason="Dedicated sandbox only"
)


def test_matrix_live():
    with connect() as a, connect() as b:
        for i, held in enumerate(MODES, 1):
            with a.transaction():
                a.execute(f"LOCK orders IN {held} MODE")
                for requested in MODES:
                    try:
                        with b.transaction():
                            b.execute(f"LOCK orders IN {requested} MODE NOWAIT")
                        conflict = False
                    except psycopg.errors.LockNotAvailable:
                        conflict = True
                    assert conflict == (requested in impact(i)["conflicts"])


def test_catalog():
    with TestClient(app) as c:
        assert c.post("/api/database/connect", json={}).is_success
        result = c.post("/api/analyze", json={"sql": SQL}).json()
        assert result["score"] is not None
        with connect() as db:
            try:
                for stmt in split(SAFE)[:3]:
                    db.execute(stmt)
                assert "PG003" not in c.post("/api/analyze", json={"sql": SQL}).text
                for stmt in split(SAFE)[3:]:
                    db.execute(stmt)
            finally:
                c.post("/api/simulator/reset", json={})
        c.post("/api/database/disconnect", json={})


@pytest.mark.parametrize("scenario", ["stop", "unsafe", "safe"])
def test_sim(scenario):
    with TestClient(app) as c:
        run = c.post("/api/simulator/start", json={"safe": scenario == "safe"}).json()[
            "id"
        ]
        chain = False
        with c.websocket_connect("/ws/simulator/" + run) as ws:
            while True:
                frame = ws.receive_json()
                if scenario == "stop" and frame["elapsed"] > 1.4:
                    c.post("/api/simulator/stop", json={})
                waiting = [r for r in frame["locks"] if r["blockers"]]
                chain |= any(
                    b["worker"] == "ml.B" and b["pid"] in q["blockers"]
                    for b in waiting
                    for q in waiting
                )
                if frame["done"]:
                    break
        print(
            scenario,
            {k: v for k, v in frame.items() if k not in ("points", "locks", "id")},
        )
        if scenario == "stop":
            assert frame["status"] == "Stopped"
        else:
            assert (
                frame["migration"] == "Committed"
                and frame["success"]
                and frame["status"] == "Finished"
            )
            if scenario == "unsafe":
                assert chain
        with connect() as db:
            assert not db.execute(
                "select pid from pg_stat_activity where application_name in ('ml.A','ml.B','ml.C0')"
            ).fetchall()
