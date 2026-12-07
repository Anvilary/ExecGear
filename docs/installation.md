# Installation, upgrade and rollback

## Source installation

From the repository, create an isolated environment and install the project:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/execgear --version
.venv/bin/execgear --help
```

Use `pipx install .` from a checked-out, trusted release revision if you prefer a CLI on PATH. Installation from a package index (`pipx install execgear`) is appropriate only after an official package release is published. Verify the package's origin before installing it.

For an official wheel, download the wheel, source distribution and `SHA256SUMS` from [GitHub Releases](https://github.com/Anvilary/ExecGear/releases/latest) into the same directory. Verify the checksums first and then install the specific wheel:

```bash
sha256sum -c SHA256SUMS
pipx install /path/to/execgear-VERSION-py3-none-any.whl
```

The wheel is pure Python but its runtime is Linux-only. ExecGear works standalone with no Agent Hub, Agent Sync, profile manager, API key, or MCP server; set `EXECGEAR_HOME` if you want to override the default XDG state directory.

## Verify installation

```bash
state=$(mktemp -d)
EXECGEAR_HOME="$state" execgear run --timeout 5 -- printf 'execgear smoke\n'
```

Review the JSON receipt and retained log. The temporary root is yours to remove after verifying completion. The default root is not used by this smoke test.

## Upgrade and rollback

Keep the old artifact and installation until its active jobs finish. Do not upgrade code in-place underneath active workers; use separate versioned environments, and keep their original commands available. Use a separate state root when qualifying an update. Verify version, successful and failing commands, cancellation and recovery before switching the caller's executable. If a candidate fails, return the caller to the previous environment and state root. Never re-execute an old workload as part of rollback. No automatic global rollout is performed.

## Migration from PollGuard 0.1.1

ExecGear's CLI, package and environment variables are renamed. The previous tool's `POLLGUARD_HOME` and `POLLGUARD_JOB` are not compatibility aliases; use `EXECGEAR_HOME` and `EXECGEAR_JOB` for new jobs. Default storage changes from `pollguard` to `execgear` under the XDG state root. Do not mix the two runtimes' active job directories.

1. Inventory retained and active PollGuard jobs using the existing installation.
2. Keep the existing PollGuard executable and storage intact; allow current jobs to finish or explicitly cancel them.
3. Install ExecGear side by side and qualify using isolated state.
4. Migrate agent instructions and optional skills to the new CLI, with the same host permissions and native waiting defaults.
5. Keep PollGuard available for reading historical receipts until their retention requirement expires.

Uninstall ExecGear only after handling its running jobs. Uninstallation does not delete state or logs. Retain or remove finished records according to [Recovery](recovery.md).
