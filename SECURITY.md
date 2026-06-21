# Security Policy

## Supported Versions

Security fixes target the latest version on the default branch.

## Reporting a Vulnerability

Please report security issues privately to the repository owner instead of opening a public issue.

Include:

- A clear description of the issue.
- Steps to reproduce.
- Affected files or commands.
- Any impact on local skill folders, generated cache files, or hook behavior.

## Security Expectations

Skill Localizer is designed to be local-first and read-only toward scanned skills.

Security-sensitive changes should preserve these invariants:

- Do not modify source skill folders during scan, refresh, search, or catalog generation.
- Do not send local skill content to external services.
- Keep persistent writes under the configured Skill Localizer cache directory.
- Keep hook commands fail-open and disableable with `SKILL_LOCALIZER_DISABLE=1`.
