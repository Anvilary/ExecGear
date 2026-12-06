# Benchmark methodology and evidence

ExecGear originated as PollGuard, a local experiment to reduce unnecessary agent polling. The current utility is positioned around recoverable execution, not guaranteed inference savings.

## Historical evidence (PollGuard, prior implementation)

One controlled Codex task compared ordinary polling, optimized native waiting and PollGuard with the same correctness oracle and equivalent command logs:

| Condition | Model requests | Routine/empty polls | Processed tokens | Wall time | Oracle |
| --- | ---: | ---: | ---: | ---: | --- |
| Original polling | 22 | 8 | 340,574 | 213.20 s | PASS |
| Optimized native waiting | 8 | 0 | 112,772 | 228.14 s | PASS |
| PollGuard | 6 | 0 | 88,814 | 225.82 s | PASS |

The native wait eliminated all eight unnecessary polling requests. The two-request difference between the optimized arms came from different exploratory tool use, not additional avoided waits. The single runs were sequential and differed in trajectory and cache/order effects. The totals include cached input and do not establish proportional billed-token, monetary or subscription savings. No general wall-time advantage is established.

Separate historical valid native-versus-PollGuard pairs showed a 15.1% processed-token increase in Claude Code and a 4.9% decrease in Antigravity. Neither established reproducible quota or polling improvements over competent native waiting. The underlying private experimental inputs are not included in the product distribution; this is a historical summary, not an independently reproducible live claim or qualification of ExecGear 0.1.2.

## Reproducible offline measurements

Run `python benchmarks/measure.py --trials 3` in a checkout with the package available. The script compares a direct blocking command, simulated one-second yielding and a guarded command. It uses deterministic synthetic workloads in disposable state, checks the exit code and compares combined output bytes. It does not call an agent or provider. The simulated wakeups are process-wait expirations, not measured inference requests. Compare ExecGear against the direct blocking baseline as well as the yielding baseline.

Report environment, exact revision, trial counts, median elapsed times and output equivalence. Do not present overhead measurements from a historical implementation as new results.

## ExecGear 0.1.2 Live Benchmark Summary

Controlled, isolated benchmark runs evaluated released ExecGear `0.1.2` (`2d2b3e4cf3096083bdf92d0ab4e9f1cc9d393523`) against native execution on:

- **Codex**: `codex-cli 0.169.0`, model `gpt-6.2-sol` (reasoning effort `medium`, `workspace-write` sandbox).
- **Antigravity**: `agy 1.5.25`, model `gemini-4-hydrogen-medium` (reasoning effort `medium`).

All runs used fresh isolated profiles without personal rules, skills, MCP servers or custom hooks. Processed input tokens (including cached reads), uncached input tokens and actual subscription consumption are distinct quantities; token totals do not establish proportional subscription or cost savings.

### Screening (~12-second build and test)

- Native Codex and Antigravity execution produced **zero unnecessary or empty polling returns** across all valid baseline runs (Conditions A and B, 4/4 per host, 100% correctness oracle pass).
- Four initial Condition C runs failed admission (`exit 125`, `not a private owned directory`) precisely because their harness state directories inherited group-write permissions (`02775`) and did not meet ExecGear's private `0700` requirement. They were classified as invalid infrastructure failures and excluded from incremental comparisons.

### Corrective Campaign (verified private `0700` `EXECGEAR_HOME` under `/tmp`)

#### Failure Diagnosis (175,064 bytes combined output, exit 23)

- Both hosts genuinely executed `execgear run` (`2` model requests, `1` tool call, `100%` diagnosis accuracy).
- ExecGear established **no inference advantage** over competent native log redirection and bounded `tail` inspection (`codex`: `34,038` processed / `3,574` uncached input tokens vs `33,852` processed / `3,388` uncached; `agy`: `21,200` processed / `13,042` uncached input tokens vs `20,938` processed / `12,772` uncached).

#### Observer Interruption and Recovery (12-second workload)

- **Antigravity (`agy 1.5.25`)**: Both native detached execution and ExecGear survived observer `SIGKILL` and recovered with `executions=1` and a valid completion artifact. ExecGear provided a recoverable event-driven completion handle (`execgear list` + `execgear wait`: `5` model requests, `20.91 s` recovery wall time, `53,782` processed / `19,478` uncached input tokens) compared to the native baseline, which used a fixed `12 s` waiting interval (`6` model requests, `30.73 s` recovery wall time, `69,558` processed / `22,858` uncached input tokens). These are **exploratory single-pair (`n=1`) results** and do not establish superiority over every possible native recovery mechanism.
- **Codex (`codex-cli 0.169.0`, `workspace-write`)**: In the tested CLI version, `workspace-write` configuration and observed recovery scenario, cross-call detached execution failed for both native `nohup` and `execgear start` because each tool call ran inside an ephemeral `bwrap` PID namespace that terminated descendants on exit. ExecGear accurately reported `state="lost"` (`returncode=null`) without inventing a successful result. Not every current or future Codex execution environment is claimed to behave identically.
