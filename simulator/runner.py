import os, time, threading, uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import psycopg
from pglast import split
from engine.parser import analyze
from engine.rewriter import propose
from .monitor import sample

SQL = "ALTER TABLE orders ALTER COLUMN user_id SET NOT NULL;"
SAFE = propose(SQL, analyze(SQL)).proposal
NAME = SAFE.split("ADD CONSTRAINT ")[1].split()[0]


def connect(name="control"):
    db = psycopg.connect(
        host="127.0.0.1",
        port=55440,
        dbname="miglint_lab",
        user="miglint",
        password=os.environ["MIGLINT_PASSWORD"],
        connect_timeout=3,
        autocommit=True,
        application_name="ml." + name,
        options="-c statement_timeout=15000 -c search_path=public -c max_parallel_workers_per_gather=0",
    )
    try:
        if db.info.server_version // 10000 != 16 or db.execute(
            "select tag from public.miglint_marker"
        ).fetchone() != ("miglint-v1",):
            raise RuntimeError("Wrong sandbox")
        return db
    except Exception:
        db.close()
        raise


def reset(db):
    db.execute("SET lock_timeout='3s'")
    db.execute(
        f"ALTER TABLE orders ALTER user_id DROP NOT NULL, DROP CONSTRAINT IF EXISTS {NAME}"
    )
    db.execute("DELETE FROM orders WHERE id>(SELECT dataset FROM miglint_marker)")
    db.execute("RESET lock_timeout")


class Run:
    def __init__(self, safe):
        self.id = uuid.uuid4().hex
        self.safe = safe
        self.stop = threading.Event()
        self.frame = dict(
            id=self.id,
            safe=safe,
            status="Preparing",
            done=False,
            locks=[],
            points=[],
            elapsed=0,
            blocked=0,
        )
        self.thread = threading.Thread(target=self.run, daemon=True)

    def run(self):
        try:
            with ExitStack() as stack:
                control = stack.enter_context(connect())
                if not control.execute(
                    "select pg_try_advisory_lock(16005439)"
                ).fetchone()[0]:
                    raise RuntimeError()
                reset(control)
                a, b, *clients = [
                    stack.enter_context(connect(n))
                    for n in ["A", "B"] + [f"C{i}" for i in range(4)]
                ]
                with ThreadPoolExecutor(10) as pool:
                    try:
                        self.work(pool, control, a, b, clients)
                    finally:
                        pids = [db.info.backend_pid for db in [a, b, *clients]]
                        control.execute(
                            "select pg_cancel_backend(pid) from pg_stat_activity where pid=any(%s) and state='active'",
                            (pids,),
                        )
                        pool.shutdown(wait=True)
                        reset(control)
            self.frame = {
                **self.frame,
                "done": True,
                "locks": [],
                "status": "Stopped" if self.stop.is_set() else "Finished",
            }
            if self.stop.is_set():
                self.frame["migration"] = "Stopped"
        except Exception as exc:
            self.frame = {
                **self.frame,
                "done": True,
                "locks": [],
                "status": "Sandbox error • " + type(exc).__name__,
            }

    def work(self, pool, control, a, b, clients):
        results = []
        waiting = set()
        stats = dict(migration="Pending", timeouts=0)
        reader = pool.submit(a.execute, "SELECT count(*),pg_sleep(8) FROM orders")
        start = time.perf_counter()
        while not any(r["worker"] == "ml.A" and r["granted"] for r in sample(control)):
            if self.stop.wait(0.05):
                return
            if reader.done() or time.perf_counter() - start > 5:
                raise RuntimeError()

        def migrate():
            stats["migration"] = "Running"
            try:
                for statement in split(SAFE if self.safe else SQL):
                    if self.stop.is_set():
                        return
                    try:
                        b.execute(statement)
                    except psycopg.errors.LockNotAvailable:
                        stats.update(timeouts=1, migration="Timeout • waiting to retry")
                        while not reader.done():
                            if self.stop.wait(0.05):
                                return
                        b.execute(statement)
                stats["migration"] = "Committed"
            except psycopg.Error as e:
                stats["migration"] = "Failed " + str(e.sqlstate)

        def query(db, i):
            t = time.perf_counter()
            ok = True
            try:
                db.execute(
                    "SELECT * FROM orders WHERE id=1"
                    if i % 2 == 0
                    else "INSERT INTO orders(user_id) VALUES(1)"
                )
            except psycopg.Error:
                ok = False
            results.append((i, round((time.perf_counter() - t) * 1000, 2), ok))

        migration = None
        busy = {}
        i = 0
        tick = 0
        while not self.stop.is_set():
            elapsed = time.perf_counter() - start
            if elapsed >= 1 and migration is None:
                migration = pool.submit(migrate)
            busy = {pid: item for pid, item in busy.items() if not item[1].done()}
            if tick <= elapsed < 9:
                tick += 0.25
                db = next((c for c in clients if c.info.backend_pid not in busy), None)
                if db:
                    busy[db.info.backend_pid] = (i, pool.submit(query, db, i))
                    i += 1
            locks = sample(control)
            waiting.update(
                busy[r["pid"]][0]
                for r in locks
                if r["pid"] in busy and not r["granted"]
            )
            points = list(results)
            times = [p[1] for p in points]
            self.frame = dict(
                id=self.id,
                safe=self.safe,
                status="Running",
                done=False,
                elapsed=round(elapsed, 2),
                locks=locks,
                points=points,
                blocked=len(waiting),
                success=sum(p[2] for p in points),
                failed=sum(not p[2] for p in points),
                avg=round(sum(times) / len(times), 2) if times else None,
                peak=max(times, default=None),
                **stats,
            )
            if elapsed >= 9 and not busy and reader.done() and migration.done():
                reader.result()
                migration.result()
                return
            if elapsed > 28:
                raise TimeoutError()
            self.stop.wait(0.1)
