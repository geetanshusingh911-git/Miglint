def sample(db):
    rows = db.execute("""SELECT a.pid, a.application_name, a.state, a.wait_event,
    pg_blocking_pids(a.pid), round(extract(epoch from clock_timestamp()-a.query_start)::numeric,3)::float8,
    l.mode,l.granted FROM pg_stat_activity a JOIN pg_locks l ON a.pid=l.pid
    WHERE a.datname=current_database() AND a.application_name LIKE 'ml.%'
    AND l.relation='public.orders'::regclass AND l.locktype='relation'
    ORDER BY a.pid""").fetchall()
    return [
        dict(
            zip(
                (
                    "pid",
                    "worker",
                    "state",
                    "event",
                    "blockers",
                    "seconds",
                    "lock",
                    "granted",
                ),
                row,
            )
        )
        for row in rows
    ]
