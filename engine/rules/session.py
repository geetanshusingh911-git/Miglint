RULES = [
    (
        "Index build blocks writes",
        "Use CONCURRENTLY outside any transaction. Budget two scans and check for invalid indexes after failure.",
    ),
    (
        "Concurrent index build will fail inside BEGIN",
        "Run separately in autocommit mode. Lock shown is for a legal build.",
    ),
    (
        "Null check may scan all rows under exclusive lock",
        "Validate a CHECK first, then set NOT NULL in a separate transaction.",
    ),
    (
        "Immediate constraint validation can stall writers",
        "Add NOT VALID, commit, then validate separately. Repair violations first.",
    ),
    (
        "Type conversion may rewrite the heap",
        "Expand, dual-write, backfill and swap after compatibility tests.",
    ),
    (
        "Default can force per-row evaluation",
        "Add nullable without default, set future default separately and backfill in batches.",
    ),
    (
        "Unbounded or excessive lock wait can stall later queries",
        "Set lock_timeout to 2s. Retry with backoff outside the transaction.",
    ),
    (
        "Removal can break clients and dependencies",
        "Retire consumers and check dependencies before dropping.",
    ),
    (
        "Repeated ALTER holds earlier locks through commit",
        "Combine compatible changes or commit independent steps separately.",
    ),
    (
        "Explicit lock restricts competing transactions",
        "Choose the weakest sufficient mode and keep the transaction short. LOCK requires a transaction.",
    ),
]


def timeout(ctx, mode, emit):
    if mode == 8 and not 0 < (ctx.current.get("lock_timeout") or 0) <= 5000:
        emit(7, 8)
