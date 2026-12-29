# repo-hygiene

Shared secret-scanning and repository hygiene workflows for Colorado Startups repositories. Both workflows are backed by the published [`SoulCraft-Org/bastion`](https://github.com/SoulCraft-Org/bastion) `v7.2.0` tag (`6ad6259ac745e3ca4ac3be70177bc7a9a2e719ae`), keeping `SoulCraft-Org` read-only.

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#EBF5FE","primaryTextColor":"#001970","primaryBorderColor":"#001970","lineColor":"#001970","textColor":"#001970"}}}%%
flowchart LR
  CS["Org repo secret-scan.yml caller"] -->|"workflow_call (SHA pin)"| RS[".github/workflows/reusable-secret-scan.yml"]
  CH["Org repo repo-hygiene.yml caller"] -->|"workflow_call (SHA pin)"| RH[".github/workflows/reusable-hygiene.yml"]
  RS --> HC["repo-hygiene/hygiene_check.py"]
  RS --> BS["Bastion v7.2.0: secret_scan.sh, private_terms.py"]
  RH --> HC
  RH --> BH["Bastion v7.2.0: public_scan.py, voice_lint.py"]
```

## Sibling checkout layout

Each reusable workflow checks out three sibling folders under `$GITHUB_WORKSPACE`:

| Folder | Contents | Why isolated |
| --- | --- | --- |
| `repo` | Caller repository (`fetch-depth: 0` for secret scan) | Keeps target files clean for scanning |
| `org-hygiene` | This repo's `repo-hygiene/` at `job.workflow_sha` | Pins helper logic to the caller's reviewed commit |
| `bastion-tools` | Sparse checkout of `SoulCraft-Org/bastion@v7.2.0` | Prevents `public_scan.py` from walking helper scripts |

## Replaced local scripts

| Retired script | Replacement | Backing implementation |
| --- | --- | --- |
| `tools/secret_scan.sh` | `.github/workflows/reusable-secret-scan.yml` | Bastion `v7.2.0` `tools/secret_scan.sh` with SHA-256-verified gitleaks `8.30.1` |
| `tools/gitleaks_gate.sh` | `.github/workflows/reusable-secret-scan.yml` with `forbid-gitleaks-toml: true` | `hygiene_check.py gitleaks-policy` plus Bastion `tools/secret_scan.sh` |
| `tools/checks.ts` | `.github/workflows/reusable-hygiene.yml` | `hygiene_check.py check --json --private-boundary` plus Bastion `tools/public_scan.py` |
| `tools/check-dashes.ts` | `.github/workflows/reusable-hygiene.yml` | `hygiene_check.py check --dashes` |

`repo-hygiene/hygiene_check.py` is standard-library Python 3 and runs under `python3 -I`. Run its unit checks with `python3 -I repo-hygiene/hygiene_check.py --self-test`.

## Inputs and secrets

### `reusable-secret-scan.yml`

| Input or secret | Type | Default | Purpose |
| --- | --- | --- | --- |
| `scan-scope` | string | `"pr-range"` | `"pr-range"` scans `base..head` on pull requests; `"full-history"` scans all ancestors on non-PR events |
| `forbid-gitleaks-toml` | boolean | `false` | Fail when the trusted commit holds `.gitleaks.toml` so default gitleaks rules apply |
| `run-private-terms` | boolean | `false` | Run Bastion `v7.2.0` `private_terms.py` against tracked files |
| `require-private-terms` | boolean | `false` | Exit 2 when `PRIVATE_TERMS` is unset on non-fork runs |
| `secrets.PRIVATE_TERMS` | secret | optional | Regex secret of terms blocked from public tracked files |

`reusable-secret-scan.yml` always reads `.gitleaks.toml` and `.gitleaksignore` from the trusted commit (`PR_BASE` on pull requests, failing closed with exit 3 if missing or unresolvable, else `GITHUB_SHA` on `push` or `workflow_dispatch`). It prints each trusted `.gitleaksignore` entry as a `::warning::` annotation.

### `reusable-hygiene.yml`

| Input | Type | Default | Purpose |
| --- | --- | --- | --- |
| `run-json` | boolean | `true` | Parse every tracked `*.json` file |
| `run-private-boundary` | boolean | `true` | Flag forbidden private filenames, folders, and `cs_` or `evidence` JSON keys |
| `run-dashes` | boolean | `true` | Flag Unicode em dashes (`U+2014`) and spaced en dashes (` U+2013 `) |
| `run-public-scan` | boolean | `true` | Run Bastion `v7.2.0` `public_scan.py generic` |
| `allow-emails-file` | string | `""` | Optional repo-relative allowlist file for `public_scan.py generic` |
| `skip-dirs` | string | `""` | Comma-separated extra directory names skipped by the dash check |
| `exclude-paths` | string | `""` | Comma-separated repo-relative paths excluded from the dash check |
| `run-voice-lint` | boolean | `false` | Run Bastion `v7.2.0` `voice_lint.py` on `voice-lint-files` |
| `voice-lint-files` | string | `""` | Newline-separated repo-relative paths or globs for `voice_lint.py` |
| `voice-lint-rules` | string | `""` | Optional repo-relative JSON rules file for `voice_lint.py` |

## Migration path

Follow these steps to retire local copies of `secret_scan.sh`, `gitleaks_gate.sh`, `tools/checks.ts`, and `check-dashes.ts` in an org repository:

1. **Copy the caller templates.** Add `.github/workflows/secret-scan.yml` from [`workflow-templates/secret-scan.yml`](../workflow-templates/secret-scan.yml) and `.github/workflows/repo-hygiene.yml` from [`workflow-templates/repo-hygiene.yml`](../workflow-templates/repo-hygiene.yml). Pin each `uses:` line to the latest full 40-character commit SHA of `Colorado-Startups/.github` `main`. Cross-repo callers pinning a branch or tag fail `check-pin` with exit 2.
2. **Match existing repo policy flags.**
   - Repos migrating off `gitleaks_gate.sh` default-rules-only scanning set `forbid-gitleaks-toml: true`.
   - Public repos with the `PRIVATE_TERMS` secret set `run-private-terms: true` and pass `PRIVATE_TERMS` under `secrets:`.
   - Repos that publish a contact email pass `allow-emails-file` pointing to a committed allowlist file.
   - Repos with intentional bad-dash test fixtures pass `exclude-paths` or `skip-dirs`.
   - Repos using prose linting enable `run-voice-lint: true` with `voice-lint-files` (and optional `voice-lint-rules`).
3. **Keep domain-specific tests.** Keep custom schema, brand, vocabulary, or data checks in the repo's own test suite. Remove only the duplicated calls to `tools/secret_scan.sh`, `tools/gitleaks_gate.sh`, `tools/checks.ts`, and `tools/check-dashes.ts` from `.github/workflows/ci.yml`, `sync.yml`, or `secret-scan.yml`.
4. **Delete retired local copies and verify.** Delete the replaced local script files, open a pull request, and confirm `ci / ci-ok`, `secret-scan`, and `hygiene` pass before merging. Update any repo ruleset that referenced an old job name.

## CI pin alignment

All org callers should share one full 40-character commit SHA pin per upstream workflow. Dependabot (`.github/dependabot.yml`) bumps full SHA pins weekly.

Re-run `family-report.mjs` from `Colorado-Startups/character-kit` (`node tools/family-report.mjs --root <clones-dir>`) to confirm all product repos report one pin across the org. When an upstream `ci-standard.yml` pin is ahead of `v7.2.0`, hold until the next published Bastion tag includes the required commit.

## Security and exit codes

| Exit code | Meaning |
| --- | --- |
| `0` | Clean |
| `1` | One or more hygiene or secret-scan findings |
| `2` | Usage error: unsafe path, invalid `scan-scope`, branch/tag pin, or missing required `PRIVATE_TERMS` |
| `3` | Infrastructure error: missing repo directory, git failure, or missing Bastion checkout |
| `4` | Broken gitleaks scanner (from Bastion `secret_scan.sh`, never treated as clean) |

All workflow inputs enter shell steps through `env:`, never direct expression interpolation in `run:`. Every remote action is pinned to a full commit SHA with `contents: read` and `persist-credentials: false`.

## Reversal

To revert a repo migration, restore the deleted local script from git history, re-enable its step in the repo workflow, and remove `.github/workflows/secret-scan.yml` or `.github/workflows/repo-hygiene.yml`.
