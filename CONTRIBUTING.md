# Contributing to ExecGear

Read [Architecture](docs/architecture.md), [Job lifecycle](docs/job-lifecycle.md) and [Security](docs/security.md) before changing process or state handling. Keep changes focused, preserve the documented CLI contract, and include regression tests for changed behavior.

- No model inference, telemetry, mandatory agent infrastructure or unnecessary runtime dependencies.
- The worker alone owns signalling and reaping; never cancel from a persisted PID.
- Keep state and failure behavior explicit. Do not infer success from missing metadata or unavailable status.
- Prefer repeatable process fixtures and deterministic synchronization to timing-only assertions.
- Use `make release-check` for release-related changes. Report exact commands, environment, outcomes and unverified areas.
- Do not submit private logs, credentials, personal agent configuration or provider transcripts.

Report security issues privately using [SECURITY.md](SECURITY.md). Preserve licensing and existing authorship. No AI attribution trailers.
