# Six-minute demonstration

Before presenting, start the launcher, confirm the simulator shows a seeded database and clear previous results. Keep [the captured queue](screenshots/queue.png) and [comparison](screenshots/comparison.png) available if Docker is unavailable. Identify them as prior measurements.

### 0:00–0:45 · The problem

“Imagine a store whose checkout queries normally finish in milliseconds. An analyst runs a long report. A developer deploys a one-line change to make user_id mandatory. Why might even the next read stop?” Open the overview and select the NOT NULL demo. “We can answer that question before changing production data.”

### 0:45–1:30 · Architecture

Point to the editor. “PostgreSQL grammar turns the file into an abstract syntax tree. Python tracks transaction boundaries and table history. The same rules serve the terminal and API. Optional catalog queries add size and column information. The supplied migration is never sent to the catalog connection.” Open database settings and connect the sandbox.

### 1:30–2:20 · Analysis

Select Analyze Migration. Read the actual estimated rows and score if available. “PG003 identifies the possible scan. PG007 tells us that our wait has no suitable bound. This score helps prioritize review. It cannot predict seconds of downtime.” Click the lock mode. Show row eight against columns one and three. “The read and write requests both conflict. In comparison, SHARE blocks writers while ordinary reads can continue.”

### 2:20–3:15 · Outage

Open Lock Simulator and start Unsafe Migration. Immediately point to the PID links. “A holds the read lock. B queues after about a second. Watch C arrive behind B. A and C would be compatible on their own.” After the run, read the measured peak and successful query count. “The chart records completed operations, so a slow query appears only when it finishes.”

### 3:15–4:20 · Repair

Return to Migration Analyzer and generate the rewrite. “The first change enforces the rule for future writes. We commit that step before scanning existing data. Validation runs under a weaker lock. Its proof lets PostgreSQL skip a second scan while setting NOT NULL. Finally we remove the temporary constraint. A validation failure would require repairing historical NULLs.” Explain why executing the whole script inside BEGIN defeats the separation.

### 4:20–5:20 · Compare

Start Safe Rewrite. “The first step still needs a strong lock. Watch the timeout count. This experiment waits until the reader finishes before a retry.” Read both rows. Compare average and peak latency, blocked queries, successes, failures and final status. A four-client pool stops submitting when saturated, so total completions may differ. If either run fails, report that outcome and inspect sandbox status.

### 5:20–6:00 · Conclusion

“Making lock duration explicit is more useful than calling a migration safe. We can inspect a change offline, estimate its scope from catalogs and reproduce a queue under controlled conditions.” Show PG005 in the rule reference. “A type conversion also needs application knowledge. The tool supplies a staged playbook for that decision.” Reset the sandbox and use the shutdown launcher.

