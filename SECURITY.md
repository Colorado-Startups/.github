# Security Policy

## Report a Vulnerability

Please do not open a public issue for a security vulnerability. Use GitHub's private vulnerability reporting form on the affected repository:

1. Open the repository's **Security** tab.
2. Click **Report a vulnerability**.
3. Describe the affected files, reproduction steps, and impact.

```mermaid
flowchart LR
  R["Reporter"] -->|"private advisory"| M["Maintainer"] --> F["Fix in private fork"] --> P["Release and advisory"]
```

## Baseline Protections

| Control | Detail |
| --- | --- |
| Fork PR safety | First-time external contributor workflows wait for approval and never receive secrets |
| Secret hygiene | Secret scanning and push protection protect public repositories |
| No credentials in Git | Never commit API keys, tokens, passwords, or private account identifiers |
