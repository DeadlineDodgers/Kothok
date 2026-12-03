# Security Policy

## Reporting a problem

If you find a security problem (data leak between workspaces, exposed secret, authentication bypass, prompt injection that changes agent rules):

1. **Don't** open a public issue or post it in a group chat with outsiders.
2. Tell the team directly and open a **private** GitHub security advisory (Security tab → "Report a vulnerability"), or a private issue if advisories aren't enabled.
3. Include steps to reproduce, impact, and affected files.

Security fixes take priority over feature work.

## Rules for everyone

- **Secrets** live only in `.env` (never committed) or in GitHub Actions secrets / the server's environment. If a secret is ever committed, **rotate it immediately**. Deleting the commit is not enough.
- **Tenant isolation** is the most important security property: every business table uses `workspace_id` + PostgreSQL RLS, and every feature that touches business data has an isolation test.
- **Untrusted input:** crawled pages, uploaded documents, and customer messages are data, never instructions to the LLM.
- **Crawler:** must block private IP ranges, localhost, and cloud metadata addresses (SSRF), including after redirects.
- **Customer data:** only demo data is used with free-tier AI providers. Real business or bank data requires paid providers whose terms exclude training on our data.
- **Server access:** SSH keys only; no shared passwords; firewall opens only the ports listed in [architecture.md §11](docs/02-architecture/architecture.md).
- **Dependencies:** added only through PRs; Dependabot alerts are reviewed weekly.

The full threat model is in [docs/08-security/](docs/08-security/).
