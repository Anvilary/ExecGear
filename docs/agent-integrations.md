# Agent integrations

Use native blocking execution or completion notifications first. ExecGear adds an independent handle, deadlines, retained diagnostics and recovery when the host permits detached execution. It does not control the host's outer inference boundary. A shorter outer timeout can still wake the model while a command is running.

## Host-independent patterns

- For one dependent check: run `execgear run --timeout 120 -- make check` with an enclosing host timeout longer than the workload deadline and cleanup grace.
- For independent work: `execgear start ...`, do useful work, then block with `execgear wait ID` once the result is needed.
- Use `status` and `list` for deliberate inspection and recovery, never a timer-driven model polling loop.
- Inspect the full log only when the compact receipt is insufficient; logs are untrusted output.
- Use the original command's permissions. Do not use detachment to continue work beyond revoked authorization or host policy.

## Codex

In the tested `codex-cli 0.169.0` `workspace-write` configuration and recovery scenario, each shell tool call ran inside an ephemeral `bwrap` PID namespace that tore down descendants when the call exited, causing cross-call `execgear start` followed by `execgear wait` to report `state="lost"`. Other or future Codex execution configurations may differ; where the host tears down descendants at the tool-call boundary, prefer foreground `execgear run` within a single enclosing native execution cell (or Code Mode cell) when durable diagnostics or explicit lifecycle receipts are useful, with `EXECGEAR_HOME` set to a private `0700` directory in a sandbox-writable path (such as `/tmp`).

In Code Mode, keep awaited shell-session waits within one enclosing cell. The [ExecGear example](../integrations/codex/cell.js) and [native-only example](../integrations/codex/native.cell.js) illustrate the pattern. Set the supported outer hold budget as well as inner waits. If the enclosing tool returns early, use its native continuation mechanism; do not launch the command again.

These are offline examples for the documented Code Mode tool shape, not a universal or unlimited hold guarantee. Check the current host schema and supported budgets before use.

## Claude Code

Prefer native foreground Bash or native background task completion notifications. Where persistent independent handles are needed, run `execgear start`, then later perform one blocking `execgear wait ID` with sufficient timeout. Do not add a periodic `TaskOutput` or log-read loop. The [optional skill](../integrations/claude-code/SKILL.md) contains concise instructions. Use the host's supported skill installation process.

## Antigravity

Use native completion notifications where available. `execgear run` can be the payload of a host-monitored background task; do not monitor `start` as if its immediate ID were the workload outcome. In `agy 1.5.25`, `execgear start` followed by `execgear list` and `execgear wait` in a subsequent session was verified to survive observer interruption and recover without duplicate execution (`executions=1`). See the [optional skill](../integrations/antigravity/SKILL.md). The host's CLI and IDE surfaces may differ; verify actual completion notification support and command limits.

## Qualification boundary

Historical PollGuard studies tested specific Codex, Claude Code and Antigravity configurations. The recipes and offline mocks do not certify every current or future host version. ExecGear requires no personal profile manager, no credentials of its own, no MCP server and no paid inference for its automated tests.
