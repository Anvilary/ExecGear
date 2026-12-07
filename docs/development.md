# Development and release validation

Use a dedicated virtual environment and the root Makefile:

```bash
make install-dev
make check
make test
make build
make smoke
make release-check
```

The runtime has no third-party dependencies. The development extra supplies formatting/lint and build tooling; Node.js is used only for the offline Codex recipe test; GNU Make is required for release-gate ordering tests. All process tests create isolated state and use bounded fixtures. They must not touch real agent configuration or production job directories.

## Verification tiers

| Tier | Scope |
| --- | --- |
| 1 | Linux CI: compile, lint, unittest, recipe mock, wheel/sdist build and installed-package smoke. No credentials or model calls. |
| 2 | Target installation, compatibility, upgrade/rollback, optional real host integration and publication-history review. No paid benchmark unless separately authorized. |

The lifecycle regressions cover inherited ignored `SIGCHLD`, cancellation in the admission transition, no fabricated success on unavailable wait status, cancellation under FIFO saturation and explicit failure after worker admission errors. Runtime tests also cover logs, exact exit codes, process-group deadlines, concurrent wait/cancel, checkpoints, observer loss and worker loss. A passing suite is not proof of arbitrary descendant containment or durable storage under power loss.

## Release

Use [the release checklist](../.github/RELEASE_CHECKLIST.md) at a pinned candidate revision. Build publishable artifacts in a fresh checkout or tracked-only source export, never in a working directory containing private untracked or ignored material. Re-run affected gates if the candidate changes. Historical private research is not part of the distributable package. Check both the current tree and reachable Git history before making the repository public. Do not publish a release or package until the maintainer approves the exact candidate and its evidence.
