from typing import Literal
from pydantic import BaseModel


class Finding(BaseModel):
    rule: str
    severity: Literal["INFO", "WARNING", "ERROR"]
    statement: str
    start: int
    end: int
    line: int
    table: str
    column: str | None
    lock: str
    conflicts: list[str]
    reads: bool
    writes: bool
    queue: bool
    scan: str
    rewrite: str
    hazard: str
    mitigation: str
    limitation: str
    automatic: bool
    transaction: bool
    metadata: dict | None = None
    score: int | None = None
    weight: int | None = None
    multiplier: float | None = None


class Report(BaseModel):
    findings: list[Finding]
    operations: list[dict]
    mode: str = "Offline"
    score: int | None = None
    proposal: str = ""
    notes: list[str] = []
    review: bool = False
