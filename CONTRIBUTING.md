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

## 3. Review and Merge

A maintainer reviews every pull request and squash-merges it once CI and DCO checks pass. First-time external fork PRs wait for one maintainer click before running workflows, and fork workflows never receive secrets.

If a repository defines its own `CONTRIBUTING.md` or `AGENTS.md`, those repository-specific rules apply on top of this default guide.
