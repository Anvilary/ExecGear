# Recovery and retention

## Interrupted caller

When the worker and its local environment survive a disconnected caller:

```bash
execgear list
execgear status JOB_ID
execgear wait JOB_ID
```

The job ID identifies the original execution; repeating wait does not launch a new one. Use the same `EXECGEAR_HOME` as the original caller. `cancel` is available if a still-running job should stop.

## Lost worker, reboot and damaged state

A released terminal gate without a committed final record is observed as `lost`, with no authoritative return code. Its workload may still be running, and its log can still grow. Do not infer completion, signal a PID from metadata, adopt the process or rerun blindly. Inspect the original workload externally and determine whether any side effects occurred. Reboot does not restart or adopt jobs. Loss of the host sandbox or PID namespace can also end the workload.

Missing or malformed state produces an explicit nonzero diagnostic rather than fabricated success. Retain the job directory for investigation. Missing or replaced logs at finalization do not erase an authoritative workload result; the receipt reports `diagnostic_error`. If log size cannot be measured, `bytes` is null. `list` continues past damaged job records, identifying them on stderr and returning 125. Atomic metadata replacement does not guarantee persistence through a crash, disk exhaustion or hardware failure.

## Retention

ExecGear never automatically rotates, deletes, uploads or syncs logs. State can contain sensitive workload output. Keep adequate disk space and restrict access. Back up needed finished records using your normal operator process. Delete only a verified finished job directory after all observers have stopped using it. A `lost` result is not proof that its workload stopped; never treat it as safe cleanup without external verification. Do not delete active state or hidden staging directories while a job is being admitted.

## Legacy PollGuard

ExecGear uses a separate default state root and environment-variable namespace. Retain the original installed PollGuard runtime and its state for any old jobs. Observe or cancel those jobs with the original executable, not ExecGear. Do not move active state directories or install a name alias over a running legacy worker. See [Installation](installation.md).
