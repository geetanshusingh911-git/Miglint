import asyncio, os, threading
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Literal
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field
from pglast.parser import ParseError
from engine.models import Report
from engine.enricher import inspect_sql
from engine.rewriter import propose
from engine.rules.session import RULES
from engine.locks import impact
from simulator.runner import Run, connect, reset

origins = ["http://127.0.0.1:3000", "http://localhost:3000"]
current = None
guard = threading.Lock()
dsn = None


@asynccontextmanager
async def lifespan(app):
    yield
    if current and current.thread.is_alive():
        current.stop.set()
        await asyncio.to_thread(current.thread.join, 20)


app = FastAPI(title="MigLint", lifespan=lifespan)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["GET", "POST"],
    allow_headers=["content-type"],
)


@app.middleware("http")
async def local(request: Request, call_next):
    if request.headers.get("origin") not in [None, *origins]:
        return JSONResponse({"detail": "Local dashboard only"}, 403)
    if request.method == "POST":
        if not request.headers.get("content-type", "").startswith("application/json"):
            return JSONResponse({"detail": "JSON required"}, 415)
        if (
            int(request.headers.get("content-length", "0")) > 500000
            or len(await request.body()) > 500000
        ):
            return JSONResponse({"detail": "Request too large"}, 413)
    return await call_next(request)


class Input(BaseModel):
    sql: str = Field(min_length=1, max_length=100000)


class Scenario(BaseModel):
    safe: bool = False


class Target(BaseModel):
    source: Literal["sandbox", "environment"] = "sandbox"


@app.get("/api/health")
def health():
    return {"ok": True, "catalog": bool(dsn)}


@app.get("/api/examples")
def examples():
    return {
        f.stem: f.read_text()
        for f in sorted(
            (Path(__file__).resolve().parents[1] / "examples").glob("*.sql")
        )
    }


@app.get("/api/rules")
def rules():
    return {f"PG{i:03}": rule for i, rule in enumerate(RULES, 1)}


@app.get("/api/locks/matrix")
def matrix():
    return [impact(i) for i in range(1, 9)]


@app.post("/api/analyze")
@app.post("/api/rewrite")
def analyze(data: Input, request: Request) -> Report:
    try:
        report = inspect_sql(data.sql, dsn)
        return (
            propose(data.sql, report)
            if request.url.path.endswith("rewrite")
            else report
        )
    except (ParseError, ValueError, RecursionError) as e:
        raise HTTPException(422, str(e))


@app.post("/api/database/connect")
def attach(data: Target):
    global dsn
    from psycopg.conninfo import make_conninfo

    candidate = (
        os.getenv("MIGLINT_DSN")
        if data.source == "environment"
        else make_conninfo(
            host="127.0.0.1",
            port=55440,
            user="miglint",
            dbname="miglint_lab",
            password=os.getenv("MIGLINT_PASSWORD", ""),
        )
    )
    if inspect_sql("SELECT * FROM orders", candidate).mode == "Offline":
        raise HTTPException(503, "Catalog unavailable. Check server environment.")
    dsn = candidate
    return health()


@app.post("/api/database/disconnect")
def detach():
    global dsn
    dsn = None
    return health()


@app.get("/api/simulator/status")
def status():
    try:
        with connect() as db:
            rows = db.execute("select dataset from miglint_marker").fetchone()[0]
    except Exception:
        rows = None
    return dict(rows=rows, run=current.frame if current else None)


@app.post("/api/simulator/start")
def start(data: Scenario):
    global current
    with guard:
        if current and current.thread.is_alive():
            raise HTTPException(409, "Simulation already active")
        if not status()["rows"]:
            raise HTTPException(503, "Start the PostgreSQL 16 sandbox first.")
        current = Run(data.safe)
        current.thread.start()
        return {"id": current.id}


@app.post("/api/simulator/stop")
def stop():
    if current:
        current.stop.set()
    return {"stopping": True}


@app.post("/api/simulator/reset")
def restore():
    global current
    with guard:
        if current and current.thread.is_alive():
            raise HTTPException(409, "Stop first")
        try:
            with connect() as db:
                if not db.execute("select pg_try_advisory_lock(16005439)").fetchone()[
                    0
                ]:
                    raise RuntimeError()
                reset(db)
            current = None
        except Exception:
            raise HTTPException(503, "Sandbox busy or unavailable")
    return status()


@app.websocket("/ws/simulator/{run_id}")
async def stream(ws: WebSocket, run_id: str):
    run = current
    if not run or run.id != run_id or ws.headers.get("origin") not in [None, *origins]:
        await ws.close(code=1008)
        return
    await ws.accept()
    try:
        while True:
            frame = run.frame
            await ws.send_json(frame)
            if frame["done"]:
                await ws.close()
                return
            await asyncio.sleep(0.1)
    except (WebSocketDisconnect, RuntimeError, OSError):
        return
