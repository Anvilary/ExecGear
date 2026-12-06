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
