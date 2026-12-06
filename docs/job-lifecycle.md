# Job lifecycle

## State transitions

```text
admission -> running -> succeeded | failed | timed_out | cancelled
                     -> launch_error | supervisor_error
                     -> lost (observer inference if gate releases without final state)
                     -> checkpoint (nonterminal observation; not stored as job state)
```

`start` acknowledges worker admission, not workload exec. If admission fails before publication there is no job. If it fails after publication, the CLI fails and retains explicit error metadata when storage permits.

## Deadlines and signals

The worker starts a monotonic deadline at workload launch. It waits on the pidfd, control FIFO and deadline in a selector. When natural completion is observable in the same event as cancellation/deadline, completion wins unless a termination reason was already selected. Otherwise cancellation or expiry selects its reason, sends TERM to the workload process group, waits up to one second and sends KILL to remaining group members before reaping the leader. Natural leader exit also triggers KILL for same-group helpers. The actual signed exit status is distinct from the supervisory reason.

A catchable INT or TERM delivered to `run` during admission is latched and forwarded. If cancellation is present before workload spawn, the worker can finish without starting it. If the workload has already started, cancellation cannot reverse its effects. `wait` and `status` do not own a job. `start` intentionally returns control independently of the worker.

A hard-killed worker cannot supervise or reap its command. A hard-killed observer does not itself cancel the worker. Use an inner deadline for jobs that may outlive their caller. Group termination is not arbitrary descendant containment; a process that creates a different session/group or delegates remote work requires its own lifecycle control. Uninterruptible I/O can delay reaping.

## Checkpoints

Declare checkpoint names during admission; the workload invokes `execgear mark NAME` after reaching a meaningful decision point. Each mark is one-shot. The worker publishes the checkpoint record before releasing its gate. Multiple waiters may observe it. A checkpoint is not a stop or approval barrier. Once terminal state is visible it takes precedence over checkpoint observations; an unreached checkpoint does not hang a completed job.

## No automatic retries

ExecGear does not retry failed, cancelled, timed-out, lost or interrupted operations. Inspect retained state and external effects before deciding whether re-execution is safe.
