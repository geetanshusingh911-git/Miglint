export default function Simulation({
  frame: f,
  rows,
  history,
  run,
  busy,
  clear,
}: any) {
  const locks: any[] = f?.locks || [],
    points: any[] = f?.points || [];
  const name = (pid: number) =>
    (locks.find((l) => l.pid === pid)?.worker || "Session") + " · " + pid;
  const active = f && !f.done;
  const peak = Math.max(1, ...points.map((p) => p[1]));
  return (
    <>
      <section>
        <div className="bar">
          <span className="tag">
            {rows
              ? rows.toLocaleString() + " seeded orders"
              : "Sandbox offline"}
          </span>
          <strong>{f?.status || "Ready for a run"}</strong>
          {f && (
            <>
              {f.elapsed}s ·{" "}
              {new Set(locks.filter((l) => !l.granted).map((l) => l.pid)).size}{" "}
              waiting · {f.migration}
            </>
          )}
        </div>
        <p>
          Only the fixed orders.user_id SET NOT NULL experiment runs here. Both
          paths start behind an eight-second reader. The rewrite retries a
          timed-out step after the reader finishes.
        </p>
        <div className="bar">
          {["Unsafe Migration", "Safe Rewrite", "Stop", "Reset sandbox"].map(
            (label, i) => (
              <button
                key={i}
                className={["danger", "primary", "", ""][i]}
                disabled={busy || (i === 2 ? !active : !!active)}
                onClick={() => run(i)}
              >
                {label}
              </button>
            ),
          )}
          <button disabled={!!active} onClick={clear}>
            Clear results
          </button>
        </div>
      </section>
      <div className="split">
        <section>
          <h2>Blocking graph</h2>
          {["A · Analytics", "B · Migration", "C · Traffic"].map((x) => (
            <p key={x}>
              {x}　
              <strong>
                {[
                  ...new Set(
                    locks
                      .filter((l) => l.worker.startsWith("ml." + x[0]))
                      .map((l) => (l.granted ? "Granted" : "Waiting")),
                  ),
                ].join(" / ") || "—"}
              </strong>
            </p>
          ))}
          {locks.some((l) => l.blockers.length) ? (
            locks.flatMap((l) =>
              l.blockers.map((id: number) => (
                <div className="edge" key={id + "-" + l.pid + l.lock}>
                  <span>{name(id)}</span> blocks → <span>{name(l.pid)}</span>
                </div>
              )),
            )
          ) : (
            <p>No blocking edges observed in this sample.</p>
          )}
        </section>
        <section>
          <h2>Application latency</h2>
          {points.length ? (
            <>
              <p>
                Peak {f.peak} ms　 /　 Mean {f.avg} ms
              </p>
              <svg
                viewBox="0 0 400 146"
                role="img"
                aria-label="Latency in milliseconds by query completion order"
              >
                {[0, 70, 140].map((y) => (
                  <path key={y} d={"M0 " + y + "H400"} stroke="#ccdadd" />
                ))}
                {points.map((p, i) => (
                  <rect
                    key={i}
                    x={(400 * i) / points.length}
                    width={350 / points.length}
                    height={Math.max(1, (140 * p[1]) / peak)}
                    y={140 - Math.max(1, (140 * p[1]) / peak)}
                    fill={p[2] ? "#008369" : "#bd423b"}
                  >
                    <title>
                      Query {p[0]} · {p[1]} ms
                    </title>
                  </rect>
                ))}
              </svg>
              <p>
                0 to {peak} ms · {points.length} queries in completion order
              </p>
            </>
          ) : (
            <p>Waiting for completed application queries.</p>
          )}
        </section>
      </div>
      <section>
        <h2>Measured comparison</h2>
        {history.length ? (
          <table>
            <thead>
              <tr>
                {[
                  "Strategy",
                  "Mean ms",
                  "Max ms",
                  "Blocked",
                  "OK",
                  "Failed",
                  "Migration",
                  "Timeouts",
                ].map((x) => (
                  <th key={x}>{x}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {history.map((h: any) => (
                <tr key={h.id}>
                  {[
                    h.safe ? "Rewrite" : "Unsafe",
                    h.avg,
                    h.peak,
                    h.blocked,
                    h.success,
                    h.failed,
                    h.migration,
                    h.timeouts,
                  ].map((x, i) => (
                    <td key={i}>{x}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p>Complete a run to record its results.</p>
        )}
        <p>
          Blocked counts distinct sampled application queries. The four-client
          pool pauses submissions while saturated.
        </p>
      </section>
      <section>
        <h2>Live relation locks</h2>
        {locks.length ? (
          <table>
            <thead>
              <tr>
                {[
                  "PID",
                  "Worker",
                  "State",
                  "Event",
                  "Mode",
                  "Granted",
                  "Blocked by",
                  "Seconds",
                ].map((x) => (
                  <th key={x}>{x}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {locks.map((l, i) => (
                <tr key={i}>
                  {[
                    l.pid,
                    l.worker,
                    l.state,
                    l.event,
                    l.lock,
                    String(l.granted),
                    l.blockers.join(", "),
                    l.seconds,
                  ].map((x, j) => (
                    <td key={j}>{x || "—"}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p>No active lock samples.</p>
        )}
      </section>
    </>
  );
}
