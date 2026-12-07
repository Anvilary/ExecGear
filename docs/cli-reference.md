# CLI reference

`execgear --help` and `execgear --version` identify the installed CLI. `python -m execgear` is equivalent when the package is importable.

## Operations

| Syntax | Contract |
| --- | --- |
| `run [--timeout SECONDS] [--checkpoint NAME]... -- COMMAND [ARG...]` | Admit, supervise and block for a terminal receipt. Catchable INT/TERM delivered during admission or observation request cancellation. |
| `start [--timeout SECONDS] [--checkpoint NAME]... -- COMMAND [ARG...]` | Print a job ID after worker admission, not proof of successful workload exec. |
| `wait ID [--until NAME]` | Block until terminal state, or an explicitly declared checkpoint if requested and still running. |
| `status ID` | Nonblocking snapshot of current or terminal state. |
| `cancel ID` | Request cancellation for a running job and block for its terminal outcome. Repeat on a terminal job to retrieve its result. |
| `list` | Emit one compact JSON line per retained job, in ID order, without diagnostic tails. Damaged jobs are identified on stderr; healthy jobs are still listed and the aggregate exit is 125. |
| `mark NAME` | Send a notification for a declared checkpoint in the current workload. Exit zero acknowledges the message, not necessarily publication. |

Timeouts are finite positive seconds, up to 604800 (one week); omission means no deadline. Up to 16 unique checkpoints can be declared. Checkpoint names use 1 to 48 ASCII letters/digits/underscore/hyphen, starting with a letter or digit. IDs use 32 lowercase hex characters.

Arguments are passed as argv without an implicit shell. Working directory and environment are inherited; stdin is `/dev/null`. `EXECGEAR_HOME` selects the local state root. The workload receives absolute `EXECGEAR_HOME` and its `EXECGEAR_JOB` ID. For pipelines, explicitly invoke a shell with the required failure semantics, for example `-- bash -o pipefail -c '...'`.

## Result format

`start` prints the admitted ID. `run`, `wait`, `status`, `cancel` and each `list` entry print a JSON object. Fields:

| Field | Meaning |
| --- | --- |
| `job`, `state`, `log` | ID, observed state, absolute log path. |
| `returncode` | Signed workload return code where known; `null` if unknown or not launched. Omitted while running. |
| `bytes` | Log size observed at finalization, or `null` with `diagnostic_error` if unavailable. Not a guarantee of later size for escaping or not-yet-reaped descendants. |
| `checkpoint` | Name of an observed nonterminal milestone. |
| `error` | Bounded workload launch or supervisor error, when available. |
| `tail` | Up to the last 1024 raw log bytes, decoded with replacement and JSON escaped, for relevant failure outcomes. |
| `diagnostic_error` | Bounded reason the diagnostic log or its metadata is unavailable or no longer identifies the original log. An authoritative exit status is preserved. |

The output is compact JSON, not a typed RPC protocol. Unknown future fields should be tolerated by callers. Read `state`; `returncode` and the CLI exit code have different meanings.

| State | CLI code | Meaning |
| --- | --- | --- |
| `succeeded` | 0 | Workload exited zero. |
| `failed` | Child code or `128 + signal` | Workload exited nonzero or by signal. |
| `timed_out` | 124 | Deadline caused termination. |
| `cancelled` | 130 | Cancellation won; `returncode` may be null if the workload was never started. |
| `launch_error` | 126 | Workload could not be spawned. |
| `supervisor_error`, `lost` | 125 | No trustworthy successful result. |
| `running`, `checkpoint` | 0 | Nonterminal snapshot, not successful completion. |

A workload may itself exit 124, 125, 126 or 130; its state is still `failed`. CLI parsing errors normally return 2. Invalid state, unavailable platform primitives, admission or local I/O errors return 125 with stderr; a worker admission failure after directory publication retains a discoverable `supervisor_error` record. Never treat missing/malformed JSON as success.
