![Anvilary Tools, practical software forged with care](https://raw.githubusercontent.com/Anvilary/.github/main/profile/assets/anvilary-readme-banner-1920x640.png)

# ExecGear

**Recoverable command execution for developers and AI agents.**

An open-source project from [Anvilary Tools](https://anvilary.tools), part of the **Gear Series**.

**Run. Wait. Recover.**

Execute noninteractive commands with event-driven waits, persistent job handles, durable logs, deadlines, cancellation and explicit checkpoints.

---

## Why ExecGear?

Long builds, tests, backups and validation jobs often generate more output than a caller needs. An interrupted agent or terminal can also lose track of a command that is still running. Repeated status checks may cause unnecessary model requests when an agent host returns control after each check.

ExecGear separates the command lifecycle from its observer. It provides:

- **Event-Driven Execution**: Wait on Linux process and control events rather than repeatedly querying status or reading logs.
- **Persistent Job Handles**: Start independent commands and retrieve their results later, including after an observer disconnects while the worker survives.
- **Durable Diagnostics**: Capture combined stdout and stderr to a private file and return a compact JSON receipt with a bounded failure preview.
- **Explicit Lifecycle Control**: Enforce monotonic deadlines, cancel a job and clean up its ordinary process group.
- **Decision-Point Checkpoints**: Wait for an explicitly declared workload milestone or its terminal result.
- **Minimal Runtime**: Python standard library only. No permanent manager, external service, inference, telemetry or network access by the tool itself.

> [!NOTE]
> Prefer the host's blocking execution or completion notifications when they are sufficient. ExecGear adds value when independent lifecycle control and recoverable results matter. It cannot force an agent host to keep a tool call open, and wrapping every short command is unnecessary.

---

## Quick Start

### Prerequisites

Linux with working pidfds (kernel 5.3 or later), Python 3.10 or later, and a private local filesystem supporting `flock`, FIFOs and atomic rename. See [Compatibility](docs/compatibility.md) for verified scope and limitations.

### Install a verified release

Download the wheel, source distribution and `SHA256SUMS` from [GitHub Releases](https://github.com/Anvilary/ExecGear/releases/latest). Verify the checksum before installing the downloaded wheel with `pipx`. See the [installation guide](docs/installation.md) for the exact commands and rollback guidance.

### Install from source

```bash
git clone https://github.com/Anvilary/ExecGear.git
cd ExecGear
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/execgear --version
```

Activate the virtual environment before following the remaining examples, or use `python -m execgear` from the checkout. See the [installation guide](docs/installation.md) for `pipx`, upgrades and rollback.

### Run a command

```bash
execgear run --timeout 900 -- make -j4 check
```

The command writes its combined output to a retained log rather than streaming it to the caller. A successful result resembles this synthetic receipt:

```json
{"job":"0123456789abcdef0123456789abcdef","state":"succeeded","returncode":0,"log":"/home/user/.local/state/execgear/0123456789abcdef0123456789abcdef/output.log","bytes":4827}
```

The CLI propagates a natural workload exit status. Inspect `state` as well as the CLI exit code to distinguish supervisory outcomes from a workload returning the same numeric code.

### Start independent work and recover its outcome

```bash
job=$(execgear start --timeout 900 -- make check)
# Do independent work, then block once when the result is needed.
execgear wait "$job"
```

Use `execgear list` or `execgear status "$job"` for operator inspection, and `execgear cancel "$job"` for cancellation. Repeating `wait` does not re-execute a command. Do not retry a lost job without independently determining what happened.

### Wait for a checkpoint

```bash
job=$(execgear start --timeout 120 --checkpoint validated -- sh -ec \
  'make validate; execgear mark validated; make stage')
execgear wait "$job" --until validated
execgear wait "$job"
```

> [!IMPORTANT]
> A checkpoint is a notification, not an approval barrier. The workload continues. Keep irreversible or approval-gated actions in a separate authorized job.

---

## Command Reference

| Command | Purpose |
| --- | --- |
| `run [--timeout SECONDS] [--checkpoint NAME] -- COMMAND ...` | Admit a job and block for the terminal outcome. |
| `start [--timeout SECONDS] [--checkpoint NAME] -- COMMAND ...` | Admit a detached job and return its handle. |
| `wait ID [--until NAME]` | Block for completion or a declared checkpoint. |
| `status ID` | Inspect an existing job without blocking. |
| `cancel ID` | Request cancellation and wait for its outcome. |
| `list` | Emit one JSON line per retained job. |
| `mark NAME` | Notify a declared checkpoint from inside its workload. |

See the [complete CLI reference](docs/cli-reference.md) for arguments, receipts and exit codes.

---

## Architecture and Security Model

```mermaid
flowchart TD
    C[Caller: human or agent] --> CLI[ExecGear CLI]
    CLI --> J[Private job directory]
    CLI --> W[Detached worker per active job]
    J --> S[Metadata, gates, log and control FIFO]
    W --> S
    W --> P[Workload process group]
    P --> S
```

A dedicated worker owns each process group and observes completion through a pidfd. Clients request cancellation through a local FIFO and persisted cancellation intent; they never signal a PID loaded from disk. File locks provide blocking observation, and metadata is replaced atomically before releasing completion gates.

ExecGear is **not a sandbox or authorization boundary**. Commands execute as the invoking Unix user with inherited privileges, working directory and environment, with stdin disconnected. The workload may access the network if the environment permits it. Use a private, trusted state directory and existing host permissions. Logs are untrusted and may contain sensitive output.

See [Architecture](docs/architecture.md), [Job lifecycle](docs/job-lifecycle.md) and [Security](docs/security.md).

---

## Agent Integrations

ExecGear is a standalone CLI. There is no required agent plugin, hook, profile manager or MCP server. The [agent integration guide](docs/agent-integrations.md) describes optional native waiting patterns and compatibility boundaries for Codex, Claude Code and Antigravity.

The historical PollGuard experiments found that well-configured native waits already eliminated most avoidable model polling. ExecGear's value is operational control, retained diagnostics and recovery. No general token, quota, cost or speed improvement is established. See [Benchmark evidence](docs/benchmarks.md).

---

## Local Development

```bash
make install-dev
make check
make test
make build
make smoke
```

These are development commands, not runtime requirements. See [Development](docs/development.md) and [Contributing](CONTRIBUTING.md) for validation and release gates.

---

## Documentation Directory

Start with the [documentation map](docs/README.md).

| Guide | Purpose |
| --- | --- |
| [Installation](docs/installation.md) | Install, upgrade, roll back and retire the legacy runtime. |
| [CLI reference](docs/cli-reference.md) | Arguments, output and exit-code contract. |
| [Job lifecycle](docs/job-lifecycle.md) | Process ownership, state transitions and control semantics. |
| [Recovery](docs/recovery.md) | Disconnects, lost workers, log retention and cleanup. |
| [Architecture](docs/architecture.md) | Package boundaries and process model. |
| [Security](docs/security.md) | Threat model and operational limits. |
| [Agent integrations](docs/agent-integrations.md) | Host-native waiting and optional usage patterns. |
| [Compatibility](docs/compatibility.md) | Tested versus intended environments. |
| [Benchmarks](docs/benchmarks.md) | Reproducible local measurements and historical evidence limits. |
| [Development](docs/development.md) | Test workflow and release qualification. |

---

## Known Boundaries and Honest Limitations

- Linux-only, noninteractive local batch jobs. No PTY, distributed execution, daemon hosting or arbitrary process adoption.
- Process-group control does not contain deliberately detached descendants, remote jobs, other sessions or containers. An uninterruptible process can delay final reaping.
- Recovery requires the original worker or a trustworthy retained terminal result. Worker loss or reboot does not restart or adopt a job.
- A catchable signal delivered during foreground admission requests cancellation, but cannot undo side effects that have already occurred. A hard-killed observer leaves the worker running.
- Logs are not rotated, truncated or automatically deleted. Metadata replacement is not a disk-full or power-loss durability guarantee.
- An agent host may still yield while ExecGear is waiting. No guarantee of eliminating model requests or saving subscription quota.

---

## Contributing and Security

See [CONTRIBUTING.md](CONTRIBUTING.md) for focused changes and validation expectations. Report vulnerabilities privately as described in [SECURITY.md](SECURITY.md).

---

## License

ExecGear is distributed under the [Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for attribution. It is maintained as part of [Anvilary Tools](https://anvilary.tools).
