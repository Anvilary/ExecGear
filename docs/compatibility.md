# Compatibility and verification

## Runtime requirements

- Linux kernel 5.3+ with usable `pidfd_open`; container and seccomp policies must permit it. The CLI probes availability before job admission.
- Python 3.10 or later. No third-party Python runtime dependencies.
- Local filesystem supporting private directory permissions, `flock`, FIFO creation and atomic rename.
- Noninteractive workloads and a host that allows detached execution for the required lifetime.

macOS, Windows, network filesystems and environments lacking these process primitives are not supported. No reboot recovery, arbitrary process adoption or remote-execution compatibility is claimed.

## Tested 0.1.2 Environments

- **GitHub CI matrix**: verified on `ubuntu-latest` across Python `3.10`, `3.11`, `3.12`, `3.13`, and `3.14` (26 Python regression tests and 2 offline JavaScript integration tests) in GitHub Actions run `47680909511` against release revision `2d2b3e4cf3096083bdf92d0ab4e9f1cc9d393523`.
- **Local Linux qualification**: Ubuntu 26.04.1 LTS (`x86_64`, Linux `7.0.0-44-generic`), Python `3.14.4`, clean wheel/sdist build, offline sdist rebuild, and isolated runtime smoke tests.
- **Agent host verification (0.1.2)**:
  - `agy 1.5.25` (`gemini-4-hydrogen-medium`): verified `execgear run` and cross-session `execgear start` / `execgear list` / `execgear wait` recovery with a private `0700` `EXECGEAR_HOME` under `/tmp`.
  - `codex-cli 0.169.0` (`gpt-6.2-sol`, `workspace-write` sandbox): verified `execgear run` within a single tool call using a private `0700` `EXECGEAR_HOME` under `/tmp`. In the tested `workspace-write` configuration and recovery scenario, cross-call `execgear start` / `execgear wait` was not supported across tool calls because Codex's `bwrap` PID namespace tore down detached descendants on tool-call exit (`state="lost"`); other or future Codex execution configurations are not claimed to behave identically.

## Evidence levels

| Environment | Meaning |
| --- | --- |
| Local process tests | Real Linux process behavior in the named test environment. |
| CI matrix | Intended verification across supported Python versions; only green runs against the exact release revision count. |
| Agent recipe mocks | Offline interface checks, not proof of a vendor host's live notification behavior. |
| Historical studies | Results from the previous PollGuard revision, not qualification of the renamed implementation. |

See [Development](development.md) for qualification gates and [Agent integrations](agent-integrations.md) for host-specific limitations. A release must record its actually tested Python/kernel combinations. A new platform or host version is not certified merely because it appears compatible in source.
