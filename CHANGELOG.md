# Changelog

## 0.1.3 (unreleased)

- Reject impossible persisted workload exit codes instead of allowing shell status truncation.
- Preserve authoritative outcomes when diagnostic logs are missing or replaced during finalization.
- Continue listing healthy jobs when another job record is damaged.
- Order release artifact smoke checks after the build, including parallel Make invocations.
- Verify source distribution contents against an explicit manifest and source bytes.
- Initialize private state and unique diagnostic logs in Codex examples; clarify verified release installation.

## 0.1.2 (2026-12-06)

- Rename PollGuard to ExecGear, the first Anvilary Gear Series utility.
- Split the runtime into cohesive CLI, admission, state, control, supervisor and result modules.
- Normalize inherited `SIGCHLD` before workload spawn and retrieve the authoritative wait status without substituting success.
- Latch cancellation during foreground admission and preserve cancellation intent if the control FIFO is saturated.
- Validate persisted state, reject symlinked data files, and preserve an authoritative result if an optional diagnostic tail is unavailable.
- Retain explicit worker admission failure state where possible and probe pidfd support before admission.
- Add package metadata, version command, release checks, documentation and offline regression coverage.
- Separate the product namespace and state root from PollGuard; retain the old installation for existing jobs and historical records.

## 0.1.1 (internal PollGuard baseline)

Standalone Linux job supervisor with durable logs, deadlines, cancellation, checkpoints, recoverable observations and historical native-agent experiments. Not a public ExecGear release.
