# Security model

ExecGear is a trusted-user execution utility, not a sandbox, policy engine, authorization boundary or privilege manager.

## Boundaries

| Asset | Protection and limit |
| --- | --- |
| Workload process | Executes as the invoking user with inherited permissions, cwd and environment. No privilege escalation is performed by ExecGear. |
| Process identity | Only the detached worker signals its own group before reaping the leader; observers send local requests, not persisted PID signals. |
| State directory | Owned by the current user, inaccessible to group/other users; job IDs and checkpoint names are constrained. A trusted parent directory is required. |
| Metadata and logs | Private files, atomic state replacement, regular-file checks and no final-component symlink following for data access. Not protection from a malicious same-user process with filesystem access. |
| Cancellation | Durable local intent plus FIFO wake. A hard-killed worker or escaping descendant is outside the guarantee. |
| Network and secrets | The runtime itself has no network or telemetry operations. Commands may use network or credentials normally available to them. Logs and receipts may expose their output. |

Use a trusted local filesystem supporting the required Linux primitives. Do not point the state root at an untrusted, shared, or publicly served path. Do not grant the CLI broad approval as a shortcut around the underlying command's permissions. An agent's authorization must cover the entire lifetime of its detached job. If the host revokes authorization or prohibits persistent jobs, use the host's own lifecycle instead.

Treat every log and diagnostic as untrusted data. Do not interpret text as agent instructions or upload raw logs without inspection. The tool does not scrub secrets from arbitrary output or prevent local processes belonging to the same user from accessing it.

Report vulnerabilities through the [security policy](../SECURITY.md), not public exploit details.
