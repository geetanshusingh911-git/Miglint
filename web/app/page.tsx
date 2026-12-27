"use client";
import { useState, useEffect } from "react";
import Editor from "react-simple-code-editor";
import Prism from "prismjs";
import "prismjs/components/prism-sql";
import { diffWords } from "diff";
import Simulation from "./sim";

const pages = [
  "Overview",
  "Migration Analyzer",
  "Lock Simulator",
  "Lock Reference",
  "Rule Reference",
];
const base = "http://127.0.0.1:8000";
async function api(path: string, data?: any) {
  const r = await fetch(
    base + "/api/" + path,
    data
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        }
      : {},
  );
  const body = await r.json();
  if (!r.ok)
    throw Error(
      typeof body.detail === "string"
        ? body.detail
        : "Check SQL input and length.",
    );
  return body;
}
const demo = "ALTER TABLE orders ALTER COLUMN user_id SET NOT NULL;";
export default function Home() {
  const [page, go] = useState(0),
    [sql, edit] = useState(demo),
    [report, set] = useState<any>(),
    [error, warn] = useState(""),
    [busy, wait] = useState(false),
    [notice, say] = useState("");
  const [examples, ex] = useState<Record<string, string>>({}),
    [matrix, mx] = useState<any[]>([]),
    [rules, rs] = useState<any>({}),
    [mode, select] = useState(""),
    [catalog, cat] = useState(false);
  const [rows, count] = useState<number>(),
    [frame, show] = useState<any>(),
    [history, save] = useState<any[]>([]);
  async function task(fn: () => Promise<any>) {
    warn("");
    wait(true);
    say("");
    try {
      await fn();
    } catch (e: any) {
      warn(
        e.message === "Failed to fetch"
          ? "API unavailable. Check port 8000 and reload."
          : e.message,
      );
    } finally {
      wait(false);
    }
  }
  function watch(id: string) {
    const socket = new WebSocket(
      base.replace("http", "ws") + "/ws/simulator/" + id,
    );
    let done = false;
    socket.onmessage = (e) => {
      const f = JSON.parse(e.data);
      show(f);
      done = f.done;
      if (done && f.status === "Finished")
        save((old) => [...old.filter((h) => h.safe !== f.safe), f]);
    };
    socket.onclose = () => {
      if (!done) {
        show(null);
        warn("Stream interrupted. Reload to check sandbox status.");
      }
    };
  }
  useEffect(() => {
    task(async () => {
      const [a, b, c, d] = await Promise.all(
        ["examples", "locks/matrix", "rules", "health"].map((p) => api(p)),
      );
      ex(a);
      mx(b);
      rs(c);
      cat(d.catalog);
      const s = await api("simulator/status");
      count(s.rows);
      if (s.run && !s.run.done) watch(s.run.id);
    });
  }, []);
  function run(i: number) {
    task(async () => {
      const s = await api(
        "simulator/" + ["start", "start", "stop", "reset"][i],
        { safe: i === 1 },
      );
      if (i < 2) watch(s.id);
      if (i === 3) {
        show(null);
        count(s.rows);
        save([]);
      }
    });
  }
  function update(text: string) {
    edit(text);
    set(null);
    warn("");
    say("");
  }
  function lint(fix: boolean) {
    task(async () => {
      set(null);
      const result = await api(fix ? "rewrite" : "analyze", { sql });
      set(result);
      select(result.findings[0]?.lock || "");
    });
  }
  function attach(source: string) {
    task(async () => {
      cat(
        (
          await api(
            "database/" + (source ? "connect" : "disconnect"),
            source ? { source } : {},
          )
        ).catalog,
      );
      set(null);
    });
  }
  const diff = report?.proposal ? diffWords(sql, report.proposal) : [];
  const values = Object.values(examples);
  return (
    <>
      <aside>
        <div className="logo">
          <svg
            width="32"
            height="36"
            viewBox="0 0 32 36"
            fill="none"
            stroke="#7ae4c3"
            strokeWidth="2.4"
          >
            <ellipse cx="16" cy="8" rx="13" ry="5" />
            <path d="M3 8v18c0 7 26 7 26 0V8M3 17c0 7 26 7 26 0" />
          </svg>
          MigLint
        </div>
        {pages.map((p, i) => (
          <button
            className={page === i ? "selected" : ""}
            key={i}
            onClick={() => {
              go(i);
              window.scrollTo(0, 0);
            }}
          >
            <b>0{i + 1}</b>
            {p}
          </button>
        ))}
        <footer className="mt-auto p-3 text-sm">
          PostgreSQL 16
          <br />
          {catalog ? "Catalog connected" : "Static analysis"}
          <br />
          <a className="underline" href={base + "/docs"}>
            API documentation ↗
          </a>
        </footer>
      </aside>
      <main>
        <small>Migration lab　/　PostgreSQL 16</small>
        <h1>{pages[page]}</h1>
        {error && (
          <section className="bad" role="alert">
            {error}
          </section>
        )}
        {busy && <p role="status">Working…</p>}
        {page === 0 && (
          <>
            <section className="hero">
              <h2>Will this migration block your application?</h2>
              <p>
                A schema change can stall new queries while it waits for a lock.
                Inspect the SQL, compare alternatives and watch a real
                PostgreSQL queue form.
              </p>
              <button
                onClick={() => {
                  update(demo);
                  go(1);
                }}
              >
                Try the NOT NULL demo →
              </button>
            </section>
            <div className="split">
              {[
                "Enter migration SQL",
                "Analyze lock risks",
                "Generate safer SQL",
                "Simulate and compare",
              ].map((x, i) => (
                <section key={x}>
                  <small>Step 0{i + 1}</small>
                  <h2>{x}</h2>
                  <p>
                    {
                      [
                        "Paste PostgreSQL or load an example. Analysis never executes the input.",
                        "See which reads and writes conflict. Connect a catalog for size-based estimates.",
                        "Review staged commands, validation scans and remaining risks.",
                        "Compare the fixed orders demo in a disposable database.",
                      ][i]
                    }
                  </p>
                  <button onClick={() => go(i === 3 ? 2 : 1)}>
                    {i === 3 ? "Open simulator" : "Open analyzer"} →
                  </button>
                </section>
              ))}
            </div>
          </>
        )}
        {page === 1 && (
          <>
            <section>
              <div className="bar">
                <select
                  aria-label="Example migration"
                  value=""
                  disabled={busy}
                  onChange={(e) => update(examples[e.target.value])}
                >
                  <option value="" disabled>
                    Load example
                  </option>
                  {Object.keys(examples).map((k) => (
                    <option key={k} value={k}>
                      {k.replaceAll("_", " ")}
                    </option>
                  ))}
                </select>
                <label className="upload">
                  Upload SQL
                  <input
                    type="file"
                    hidden
                    disabled={busy}
                    accept=".sql,.txt"
                    onChange={async (e) => {
                      const f = e.target.files?.[0];
                      if (f) update(await f.text());
                      e.target.value = "";
                    }}
                  />
                </label>
                <button disabled={busy} onClick={() => update("")}>
                  Clear
                </button>
                <span className="tag ml-auto">
                  {catalog ? "Catalog connected" : "Offline analysis"}
                </span>
              </div>
              <Editor
                textareaId="editor"
                disabled={busy}
                value={sql}
                onValueChange={update}
                highlight={(code) =>
                  Prism.highlight(code, Prism.languages.sql, "sql")
                }
                padding={18}
                className="editor"
                style={{
                  fontFamily: "Consolas,monospace",
                  fontSize: 15,
                  minHeight: 160,
                }}
              />
              <div className="bar">
                <button
                  className="primary"
                  disabled={busy || !sql.trim()}
                  onClick={() => lint(false)}
                >
                  Analyze Migration
                </button>
                <button
                  disabled={busy || !sql.trim()}
                  onClick={() => lint(true)}
                >
                  Generate Safe Rewrite
                </button>
              </div>
              <details>
                <summary>Read-only database settings</summary>
                <p>
                  Use the demo database or set MIGLINT_DSN on the API server.
                  Only catalog queries run. Shared across local tabs.
                </p>
                <div className="bar">
                  <button onClick={() => attach("sandbox")}>
                    Connect sandbox
                  </button>
                  <button onClick={() => attach("environment")}>
                    Use server DSN
                  </button>
                  <button onClick={() => attach("")}>Disconnect</button>
                </div>
              </details>
            </section>
            {report ? (
              <>
                <section>
                  <div className="bar">
                    <span className="tag">{report.mode}</span>
                    <strong>{report.findings.length} findings</strong> ·{" "}
                    {report.score != null
                      ? "Highest scored risk " + report.score + "/100"
                      : ["ERROR", "WARNING", "INFO"].find((s) =>
                          report.findings.some((f: any) => f.severity === s),
                        ) || "No matching hazards"}{" "}
                  </div>
                  <p>
                    Scores are estimates. Missing metadata leaves a finding
                    unscored. Only supported DDL is checked.
                  </p>
                  {report.notes.map((n: string, i: number) => (
                    <p className="whitespace-pre-line" key={i}>
                      {n}
                    </p>
                  ))}
                  {report.proposal && (
                    <>
                      <h2>
                        {report.review
                          ? "Partial rewrite · review required"
                          : "SQL candidate · run separately in autocommit"}
                      </h2>
                      <div className="split">
                        {[false, true].map((right) => (
                          <div className="min-w-0" key={String(right)}>
                            <strong>
                              {right ? "Proposed SQL" : "Original SQL"}
                            </strong>
                            <pre>
                              {diff.map((d, i) =>
                                (right && d.removed) ||
                                (!right && d.added) ? null : (
                                  <span
                                    key={i}
                                    className={
                                      d.added
                                        ? "bg-emerald-800"
                                        : d.removed
                                          ? "bg-red-900"
                                          : ""
                                    }
                                  >
                                    {d.value}
                                  </span>
                                ),
                              )}
                            </pre>
                          </div>
                        ))}
                      </div>
                      <div className="bar">
                        <button
                          onClick={() =>
                            task(async () => {
                              await navigator.clipboard.writeText(
                                report.proposal,
                              );
                              say("Copied");
                            })
                          }
                        >
                          Copy SQL
                        </button>
                        <a
                          className="action"
                          download="miglint-review.sql"
                          href={
                            "data:text/plain;charset=utf-8," +
                            encodeURIComponent(report.proposal)
                          }
                        >
                          Download SQL
                        </a>
                        {notice}
                      </div>
                    </>
                  )}
                  {report.findings.map((f: any, i: number) => (
                    <article
                      key={i}
                      className={mode === f.lock ? "active" : ""}
                      onClick={() => {
                        select(f.lock);
                        const el = document.getElementById(
                          "editor",
                        ) as HTMLTextAreaElement;
                        el.focus();
                        const offset = (n: number) =>
                          Array.from(sql).slice(0, n).join("").length;
                        el.setSelectionRange(offset(f.start), offset(f.end));
                      }}
                    >
                      <div className="bar">
                        <span className={"tag " + f.severity}>
                          {f.severity}
                        </span>
                        <strong>
                          {f.rule} · {f.table}
                          {f.column ? "." + f.column : ""}
                        </strong>
                        Line {f.line}
                        <button
                          className="ml-auto"
                          onClick={(e) => {
                            e.stopPropagation();
                            select(f.lock);
                            go(3);
                          }}
                        >
                          {f.lock} ↗
                        </button>
                      </div>
                      <h3>{f.hazard}</h3>
                      <p>
                        Blocks{" "}
                        {f.reads
                          ? "reads and writes"
                          : f.writes
                            ? "writes"
                            : "neither ordinary reads nor writes"}{" "}
                        directly.{" "}
                        {f.queue ? "Later conflicting requests may queue." : ""}{" "}
                        Scan • {f.scan}　 Rewrite • {f.rewrite}
                      </p>
                      <strong>{f.mitigation}</strong>
                      <p>{f.limitation}</p>
                      {f.metadata && (
                        <details>
                          <summary>
                            Risk {f.score ?? "unscored"} · Weight {f.weight} · ×
                            {f.multiplier ?? "?"} · {f.metadata.rows} estimated
                            rows · {f.metadata.bytes} bytes
                          </summary>
                          <p>Cumulative counters, not rates</p>
                          <pre>{JSON.stringify(f.metadata, null, 2)}</pre>
                        </details>
                      )}
                    </article>
                  ))}
                  <details>
                    <summary>Operation details and conflicts</summary>
                    <pre>{JSON.stringify(report.operations, null, 2)}</pre>
                  </details>
                </section>
              </>
            ) : (
              <p>Analyze SQL to see lock modes, hazards and mitigations.</p>
            )}
          </>
        )}
        {page === 2 && (
          <Simulation
            {...{ frame, rows, history, run, busy }}
            clear={() => {
              show(null);
              save([]);
            }}
          />
        )}
        {page === 3 && (
          <section>
            <h2>Table lock compatibility</h2>
            <p>
              Row requests a lock. Column already holds one in another
              transaction. SELECT uses 1, ordinary writes use 3.
            </p>
            <span className="tag">✓ compatible</span>{" "}
            <span className="tag bad">× conflict</span>
            <table className="matrix my-5">
              <thead>
                <tr>
                  <th>Requested ↓　 Held →</th>
                  {matrix.map((m, i) => (
                    <th key={i} title={m.lock}>
                      {i + 1}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {matrix.map((m, i) => (
                  <tr
                    key={i}
                    className={mode === m.lock ? "active" : ""}
                    onClick={() => select(m.lock)}
                  >
                    <th>
                      {i + 1}　{m.lock}
                    </th>
                    {matrix.map((n) => {
                      const c = m.conflicts.includes(n.lock);
                      return (
                        <td
                          key={n.lock}
                          title={n.lock}
                          className={c ? "bad" : ""}
                        >
                          {c ? "×" : "✓"}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
            <p>
              A compatible query can still wait behind a conflicting request
              earlier in the queue. Locks generally last until transaction end.
            </p>
          </section>
        )}
        {page === 4 &&
          Object.keys(rules).map((id, i) => (
            <section key={id}>
              <small>{id}</small>
              <h2>{rules[id][0]}</h2>
              <pre>{values[[0, 1, 2, 3, 5, 6, 7, 8, 10, 9][i]]}</pre>
              <strong>
                {
                  [
                    "SHARE",
                    "Rejected in transaction",
                    "ACCESS EXCLUSIVE",
                    "ACCESS EXCLUSIVE · FK uses SHARE ROW EXCLUSIVE on both tables",
                    "ACCESS EXCLUSIVE",
                    "ACCESS EXCLUSIVE",
                    "ACCESS EXCLUSIVE",
                    "Usually ACCESS EXCLUSIVE",
                    "Strongest required mode retained",
                    "Requested mode, default ACCESS EXCLUSIVE",
                  ][i]
                }
              </strong>
              <p>{rules[id][1]}</p>
            </section>
          ))}
      </main>
    </>
  );
}
