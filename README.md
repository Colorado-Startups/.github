# .github

The Colorado Startups organization's `.github` repository. It holds the organization's profile page and the CI tooling its repositories share.

Brand: [Colorado Startups brand guide](https://colorado-startups.github.io/brand/) ([`Colorado-Startups/brand@v6.1.0`](https://github.com/Colorado-Startups/brand/releases/tag/v6.1.0), Decisions 152 and 154; Decision 156 on [`brand@main`](https://github.com/Colorado-Startups/brand/blob/main/decisions.md))

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#EBF5FE","primaryTextColor":"#001970","primaryBorderColor":"#001970","lineColor":"#001970","textColor":"#001970"}}}%%
flowchart LR
  T["workflow-templates/cloud-test.yml"] -->|"copied by org repos"| R["Org repo caller workflow"]
  R -->|"workflow_call"| W[".github/workflows/cloud-test.yml"]
  W --> P["cloud-test/cloud_test.py (plan and allowlist)"]
  P -->|"entry JSON via env"| S[".github/actions/setup/action.yml + CI_RUNNER shards"]
  M[".github/workflows/ci-pool-meter.yml (hourly)"] --> CP["ci-pool/ci_pool.py"]
  CP -->|"writes ledger and usage"| V["Org variable CI_POOL"]
  V -.->|"read by ci-standard.yml"| S
  HT["workflow-templates/{secret-scan,repo-hygiene}.yml"] -->|"copied by org repos"| HC["Org repo hygiene callers"]
  HC -->|"workflow_call"| HW["reusable-secret-scan.yml and reusable-hygiene.yml"]
  HW --> RH["repo-hygiene/hygiene_check.py + Bastion v7.2.0"]
  PR["profile/README.md"] --> ORG["GitHub organization overview"]
  Q["quality/ + .github/workflows/pages.yml"] --> GP["GitHub Pages (Process and Quality)"]
```

## Architecture and components

| Directory / Component | Purpose | Key Files / Commands |
|---|---|---|
| [`profile/`](profile/README.md) | The organization's profile page | `profile/README.md` |
| Planning & Wiki | `.github` intentionally has no dedicated repo board; CI bugs and chores live in Issues, and cross-repo/org-infra epics live on private org board `#27` | [Issues](https://github.com/Colorado-Startups/.github/issues) · [Colorado Startups org board #27](https://github.com/orgs/Colorado-Startups/projects/27) (org members) · [Org Wiki](https://github.com/Colorado-Startups/.github/wiki) |
| [`cloud-test/`](cloud-test/README.md) | Tool behind the shared cloud-test workflow running repo tests on hosted runners | `cloud-test/cloud_test.py`, `python3 -I cloud-test/cloud_test.py --self-test`, `check --allowlist=.github/cloud-test.json` |
| [`ci-pool/`](ci-pool/README.md) | Meter for the organization's pool of free CI minutes | `ci-pool/ci_pool.py`, `python3 -I ci-pool/ci_pool.py --self-test` |
| [`repo-hygiene/`](repo-hygiene/README.md) | Reusable secret-scan and repo hygiene helper CLI backed by `SoulCraft-Org/bastion@v7.2.0` | `repo-hygiene/hygiene_check.py`, `python3 -I repo-hygiene/hygiene_check.py --self-test` |
| `workflow-templates/` | Caller templates a repository copies | `cloud-test.yml`, `secret-scan.yml`, `repo-hygiene.yml` (plus `.properties.json` files) |
| `.github/` | Shared workflows, setup action, and this repository's own checks | `cloud-test.yml`, `reusable-secret-scan.yml`, `reusable-hygiene.yml`, `ci-pool-meter.yml`, `ci.yml`, `self-test.yml`, `secret-scan.yml`, `pages.yml`, `.github/actions/setup/action.yml` |
| `quality/` | Bastion v7.2.0 configs for Process and Quality, Speed and Consumption pages | `quality/config.json`, `quality/process/config.json`, `quality/targets/docs.json` |

## License

| Paths | Terms |
|---|---|
| The code: `ci-pool/`, `cloud-test/`, `repo-hygiene/`, `workflow-templates/`, `.github/` | [CC0 1.0](LICENSES/CC0-1.0.txt) OR [0BSD](LICENSES/0BSD.txt), whichever you prefer |
| Everything else, including the profile text | [CC0 1.0](LICENSE) |

Use any of it for anything, with no credit needed. Both texts are in [`LICENSES/`](LICENSES/).
