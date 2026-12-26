# Copilot Instructions: Colorado-Startups/.github

Follow [`AGENTS.md`](../AGENTS.md) and [`CONTRIBUTING.md`](../CONTRIBUTING.md).

- Scope: org profile (`profile/README.md`), org-wide community health defaults (`CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `.github/ISSUE_TEMPLATE/`, `.github/PULL_REQUEST_TEMPLATE.md`), shared CI tooling (`ci-pool/`, `cloud-test/`, `workflow-templates/`), and `quality/`.
- Verification: run `python3 -I cloud-test/cloud_test.py --self-test` and `python3 -I ci-pool/ci_pool.py --self-test` when touching those tools.
- Hygiene: never commit secrets, tokens, personal data, or private repo names; use zero em dashes and zero spaced en dashes.
- Commits: sign off every commit with `git commit -s` (DCO) and open pull requests against `main`.
