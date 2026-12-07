# ExecGear architecture

ExecGear is a single-machine Linux command supervisor for noninteractive workloads. It uses one detached Python worker per active job, not a persistent service. It has no runtime dependency outside the Python standard library and Linux primitives.

## Module boundaries

| Module | Responsibility |
| --- | --- |
| `execgear/__init__.py` | Product version and package identity. |
| `execgear/__main__.py` | Module execution entry point. |
| `execgear/cli.py` | Parse arguments, dispatch commands, own foreground cancellation handling. |
| `execgear/jobs.py` | Admission, worker launch, lock-backed observation. |
| `execgear/state.py` | Private paths, regular-file access, validated metadata, atomic publication. |
| `execgear/control.py` | FIFO messages and persistent cancellation intent. |
| `execgear/supervisor.py` | Sole owner of the workload group; deadline, checkpoints, signalling and reaping. |
| `execgear/results.py` | JSON receipts, diagnostics and exit-code mapping. |

```mermaid
flowchart TD
    CLI[CLI] --> Jobs[Jobs]
    CLI --> Control[Control]
    CLI --> Results[Results]
    Jobs --> State[State]
    Jobs --> Control
    Jobs -. launches exact package .-> Supervisor[Detached supervisor]
    Supervisor --> State
    Supervisor --> Control
    Supervisor --> Linux[pidfd, selector, process group]
    Results --> State
    State --> FS[Local filesystem]
    Control --> FS
```

## Invariants

- Only the detached worker signals its own workload group, before reaping the leader. Observers do not signal persisted PIDs.
- The worker explicitly restores `SIGCHLD` to default before spawning. The authoritative exit code comes from `waitpid`, not a guessed success fallback.
- A job directory is published only after state, gates and control FIFO exist. Gates are inherited by the worker, not by the workload.
- A terminal state is published before remaining gates are released. Diagnostic log failures do not discard a known workload outcome. If the owner disappears first, an observer reports `lost` rather than inferring a result.
- Cancellation is latched during foreground admission. The persisted cancellation request also survives a full control FIFO; the FIFO is a notification channel.
- Worker code is imported from the exact package used by the CLI in an isolated interpreter, not from an arbitrary workload cwd or `PYTHONPATH`.
- The supervisor owns transitions; observers format results and do not rewrite job metadata.

## Storage layout

```text
$EXECGEAR_HOME/
  <32 lowercase hexadecimal characters>/
    state.json
    output.log
    control
    gate-
    gate-<checkpoint>
    mark-<checkpoint>     # reached checkpoints only
    cancel-requested     # when requested
```

Default root: `$XDG_STATE_HOME/execgear`, otherwise `~/.local/state/execgear`. The directory and each job directory must be owned by the current Unix user and inaccessible to group and other users. Job files are private. Trusted parent paths and a local filesystem are required.

A hidden `.ID` staging directory can remain after an abrupt admission interruption. It is not discoverable as a job. Do not clean it while admission is active. See [Recovery](recovery.md).
