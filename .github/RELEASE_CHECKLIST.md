# ExecGear release checklist

Version, candidate SHA, branch, environment, rollback artifact and release approval must be recorded before publication.

- [ ] Candidate is frozen, clean and version/changelog match.
- [ ] `make -j4 release-check` passes on the exact clean source revision without uncommitted workflow edits.
- [ ] Required GitHub CI matrix (Python 3.10-3.14, Node 24) is green at that SHA; no known relevant flaky or skipped tests.
- [ ] Built wheel and source distribution contain only intended public files, match clean-source provenance, and install in fresh environments.
- [ ] CLI, exit status, deadlines, concurrent cancellation, recovery, checkpoint and failure-path tests pass.
- [ ] Target Linux/Python environments and actual host compatibility evidence are documented.
- [ ] Existing PollGuard deployment and retained jobs have a side-by-side upgrade and rollback plan.
- [ ] Public tree, package artifacts and reachable history reviewed for credentials, profile data and private research.
- [ ] Source provenance, Apache-2.0 license and attribution verified.
- [ ] Product name/package availability verified; README, links and limitations accurate (README badges and visual branding are intentionally deferred and not release gates).
- [ ] Private vulnerability reporting configuration verified.
- [ ] Maintainer explicitly approves repository visibility, release tag and package publication.

No earlier green test run certifies a changed candidate. No implicit public release or production migration.
