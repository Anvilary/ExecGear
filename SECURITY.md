# Security Policy

## Supported versions

ExecGear is pre-1.0 software. Security maintenance targets the current supported release line. There is no LTS or guaranteed backport/SLA commitment.

## Reporting a vulnerability

Do not open a public issue containing exploit details. Use GitHub private vulnerability reporting (Security > Report a vulnerability) when enabled. If unavailable, request a private contact channel without disclosing sensitive details in public.

Include the exact version or revision, Linux/Python environment, minimal reproduction, affected boundary and impact. Remove credentials, private paths and unrelated logs. Reports are reviewed on a best-effort basis; there is no bug bounty program.

See [Security model](docs/security.md) for the trusted-user execution boundary. ExecGear does not sandbox commands or isolate hostile code running as the same user.
