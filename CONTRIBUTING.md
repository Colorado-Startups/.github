# Contributing to Colorado Startups

Thank you for contributing to Colorado Startups open-source repositories. Every repository uses the same contribution flow.

```mermaid
flowchart LR
  I["Idea in Discussions"] --> A["Issue"] --> F["Fork and branch"] --> PR["Pull request"] --> C["CI checks"] --> M["Maintainer squash merge"]
```

## 1. Start

| You have | Do |
| --- | --- |
| An idea or question | Open a Discussion on the repository's **Discussions** tab |
| A bug or improvement | Open an Issue with reproducible steps |
| A security vulnerability | Use the repository's private **Security** reporting form; never open a public issue |
| Ready to build | Pick an open issue labeled `good first issue` |

## 2. Make a Change

| Rule | Why |
| --- | --- |
| One focused change per pull request, with tests for code | Small PRs review quickly and stay easy to revert |
| Sign off every commit with `git commit -s` | Required by the Developer Certificate of Origin (DCO) check |
| Keep secrets, personal data, and private account IDs out of public repos | Every repository in this org's public set is readable by everyone |
| Disclose AI tool assistance in the PR description | Helps reviewers calibrate their checks |
| Keep prose plain with no em dashes or spaced en dashes | Matches org writing hygiene |

## 3. Contributor Ladder

Every public repository uses a three-tier access model so anyone can contribute immediately while `main` and secrets stay protected.

```mermaid
flowchart LR
  T1["Tier 1: Open Community<br/>Forks · Issues · Discussions · Wikis"] --> T2["Tier 2: community-triage<br/>Triage on public repos · Write on public boards"] --> T3["Tier 3: Core maintainers<br/>Write + protected main · Copilot Agents"]
```

| Tier | Access | What You Can Do | Security Boundary |
| --- | --- | --- | --- |
| **Tier 1: Open Community** | Any GitHub user (no invite required) | Open **Issues** and **Discussions**, edit public **Wikis**, submit **fork + PR** code changes, and use your own AI agent guided by each repo's `AGENTS.md`. Public Project boards auto-add open Issues and PRs automatically (`is:issue,pr is:open`). | Protected `main` requires review; first-time fork CI waits for one maintainer approval click and gets zero secrets. |
| **Tier 2: `community-triage`** | Active volunteers invited to the `community-triage` team | Everything in Tier 1, plus **Triage** on public repos and **Write** on public Project boards: create and move Project cards, label/assign/close Issues and PRs, and mark Discussion answers. | No push access to `main`, no PR merge/approval power, no secret or settings access. |
| **Tier 3: Core `maintainers`** | Trusted repeat contributors | Everything in Tier 2, plus **Write** access: push feature branches, approve first-time fork CI runs, and trigger GitHub Copilot coding agents on isolated `copilot/*` branches. | Branch rulesets protect `main`; GitHub blocks Copilot and the requester from approving or merging its own PR. |

## 4. Review and Merge

A maintainer reviews every pull request and squash-merges it once CI and DCO checks pass. First-time external fork PRs wait for one maintainer click before running workflows, and fork workflows never receive secrets.

If a repository defines its own `CONTRIBUTING.md` or `AGENTS.md`, those repository-specific rules apply on top of this default guide.
