<h1 align="center"><img src="docs/social-preview.png" alt="backlog-kit: Claude Code skills. Your backlog is plain markdown. Claude works it to done through quality gates." width="100%"></h1>

[![CI](https://github.com/jpablodrexler/backlog-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/jpablodrexler/backlog-kit/actions/workflows/ci.yml) [![Release](https://img.shields.io/github/v/release/jpablodrexler/backlog-kit)](https://github.com/jpablodrexler/backlog-kit/releases)

**Your backlog is plain markdown in the repo, or GitHub issues if you prefer, and Claude works it to done through quality gates. Nothing is committed without you.**

- **Plan it:** features and bugs are rows in a markdown table plus one brief each (a user story with acceptance criteria), under `docs/backlog/`. Or [one GitHub issue per item](#backlog-in-github-issues), chosen per project.
- **Build it:** one request takes an item from branch to implementation, review, tests, spec check and archive, with each phase in its own subagent.
- **Keep control:** the result stays uncommitted on a branch for you to review. There is no server, database or config to set up.

[Quick start](#quick-start) · [How it compares](#why-this-and-not-something-else) · [The loop](#the-loop) · [In use](#in-use)

## Quick start

```
/plugin marketplace add jpablodrexler/backlog-kit
/plugin install backlog-kit@backlog-kit
```

Then just talk to Claude:

- "Plan a feature: dark-mode toggle" → `feature-plan` drafts the row and the brief (a user story with acceptance criteria), asks for the story points (suggesting a value from its [estimation rubric](docs/estimation.md)) and asks before writing.
- "What should I work on next?" → `features-next` / `bugs-next`.
- "What did we ship this month, and how fast are we going?" → `backlog-report`.
- "What can I build next, and when could the backlog be done?" → `backlog-forecast` (how to read its P50 / P85 ranges: [forecasting](docs/forecasting.md)).
- "Start the next cycle" / "Close the cycle, were my estimates right?" → `backlog-cycle`.
- "Develop the next feature" / "Fix BUG-004" → `feature-development` / `bug-fix`.
- "Finish the feature, open the PR" → `gitflow`. After merging: "clean up the branches".

That is all the setup there is. Backlog files are created on first use in `docs/backlog/`, and the work follows git-flow branches. To use GitHub issues instead, see [below](#backlog-in-github-issues).

## Backlog in GitHub issues

A project can keep its features and bugs in GitHub issues instead of files. Add to `.backlog-kit.toml`:

```toml
[backlog]
storage = "github"
```

The issues are then the only backlog: one per feature (label `feature`) and per bug (label `bug`), closed when finished, with the issue number as the id. The skills are used the same way; they read and write the issues and no backlog files. It needs the `gh` CLI, signed in. A project that already has a file backlog moves it over with one command. The layout of an issue, the commands and the move are in [backlog storage](shared/backlog-storage.md).

## In use

The kit was extracted from two of its author's projects and runs on both. One of them is public: [jp-photo-manager](https://github.com/jpablodrexler/jp-photo-manager), a photo-management suite with a WPF desktop app and a Java/Spring Boot + Angular web app. The web app's backlog is run with these skills. They grew out of that project's own workflow skills, which it replaced with the kit's on 2026-10-14 ([decision 0001](https://github.com/jpablodrexler/jp-photo-manager/blob/develop/JPPhotoManagerWeb/docs/decisions/0001-replace-workflow-skills-with-backlog-kit.md)) and has updated to each release since.

A snapshot from November 2026 (`develop` branch, counted by `features-status` and `bugs-status`): 82 features (49 implemented, 33 planned, 107 story points still to do) and 8 open bugs. The links below show the current state.

It doubles as a worked example, so you can see what a backlog looks like before installing anything:

- [Its features](https://github.com/jpablodrexler/jp-photo-manager/issues?q=is%3Aissue+label%3Afeature) and [bugs](https://github.com/jpablodrexler/jp-photo-manager/issues?q=is%3Aissue+label%3Abug): kept in GitHub issues, one per item, closed when finished. [`definition-of-done.md`](https://github.com/jpablodrexler/jp-photo-manager/blob/develop/JPPhotoManagerWeb/docs/backlog/definition-of-done.md) and [`estimation-anchors.md`](https://github.com/jpablodrexler/jp-photo-manager/blob/develop/JPPhotoManagerWeb/docs/backlog/estimation-anchors.md) stay files.
- [A feature brief](https://github.com/jpablodrexler/jp-photo-manager/issues/312): a user story with acceptance criteria, the text `feature-development` builds from.
- [`.backlog-kit.toml`](https://github.com/jpablodrexler/jp-photo-manager/blob/develop/.backlog-kit.toml): this project's settings, including where its backlog lives.
- [`.claude/skills/`](https://github.com/jpablodrexler/jp-photo-manager/tree/develop/.claude/skills): the kit's skills as installed by copy (`tools/install.py`), next to the project's own stack skills.

## Why this and not something else

- **Instead of GitHub Issues, Linear or Jira:** by default the backlog lives in the repo (a project can [keep it in GitHub issues](shared/backlog-storage.md) instead), so Claude reads and updates it with the code, and it shows up in diffs and PRs. There is no sync, API token or second tool. If your team already works in an issue tracker, `backlog-import` pulls open issues in, reviewed one by one.
- **Instead of a long `CLAUDE.md` or an ad-hoc prompt:** the workflow is split into small skills with fixed phases and gates. A review always runs, each report is checked before the next step, and every requirement is proven against the spec before the item is archived. A single prompt can skip those steps. These skills can't.
- **Alongside OpenSpec:** the kit does not replace it. If the repo has an `openspec/` folder, the spec comes from there. Otherwise the feature brief is the spec.
- **Not a project-management suite:** there are no boards, assignees or notifications. It fits one person, or a small team that is already working in git.

## What this is, and what it isn't

It is a supervised delivery pipeline inside Claude Code: it plans, builds, reviews, proves and archives one item at a time, and you review the result. Think of it as a small software factory for one developer or a small team, with you at the end of the line.

It is not an autonomous factory. There is no daemon, queue or scheduler, and nothing is triggered from CI. Every run starts from a request you make in a Claude Code session. The batch runners (`features-batch-development`, `bugs-batch-fix`) can work through several items while you are away, but they still run each item through the same gates, check in when a blocker needs a human decision, and leave the result uncommitted unless you ask.

## The core skills

| Skill | What it does |
| --- | --- |
| `feature-plan`, `bug-report` | add an item to the backlog (row + brief) |
| `features-next`, `bugs-next` | recommend what to do next |
| `features-status`, `bugs-status` | show the state of the backlog |
| `features-triage`, `bugs-triage` | find items that are not ready to build or fix: no estimate, too big, no repro, duplicates |
| `backlog-import` | bring open GitHub / GitLab issues into the backlog, reviewed one by one |
| `backlog-report` | what was delivered per week, velocity, and weeks left at that pace |
| `backlog-forecast` | what fits in the next cycle, a plan by cycle with dates, and when the known backlog could be finished, as ranges |
| `backlog-cycle` | plan a cycle from the forecast, close it against what was delivered, a light retro, and the calibration of the estimates |
| `features-archive`, `bugs-archive` | move finished items to the implemented / fixed tables |
| `feature-development`, `bug-fix` | do one item end to end (below) |
| `gitflow` | branches, PR, release, tag, clean up |
| `decision-record` | record a design decision as a short numbered note |

**`feature-development` phases** — each runs in a subagent, and the ones that do not apply to your project are skipped (you are asked, or it is stated plainly):

1. Propose — pick the feature, create the branch, write the spec (the brief, `features/NNN-name.md` or the issue's text, is the spec; [OpenSpec](https://github.com/Fission-AI/OpenSpec) is used only if the repo has an `openspec/` folder).
2. Implement, then a review gate run by the orchestrator — a code review always; database / security / viewport reviews only when the change touches those; each in its own subagent, each report checked before the next step.
3. Tests *(optional)*  4. E2E *(optional)*  5. Build *(optional)*
6. Prove each requirement against the spec (its own subagent), then sync docs, archive the change and move the item to implemented.
7. Commit *(only when you ask)*.

`bug-fix` is the same shape, starting from a failing regression test. You ask in plain words ("develop X", "stay on this branch", "commit as you go"); by default both leave the result **uncommitted** on the branch for you to review.

## The loop

![The loop in four groups. Backlog: backlog-import, feature-plan, bug-report, features-triage, bugs-triage, features-next, bugs-next. Develop + verify: gitflow, feature-development, bug-fix, code-reviewer, database-reviewer, security-reviewer, spec-compliance-check, docs-sync, features-archive, bugs-archive, and the batch runners features-batch-development and bugs-batch-fix. Ship: commit, PR, review, merge and clean up with gitflow. Around the loop: features-status, bugs-status, backlog-report, backlog-forecast, backlog-cycle, decision-record, architecture-reviewer, product-scope-roaster, dependency-upgrade.](docs/loop.svg#gh-light-mode-only)
![The loop in four groups. Backlog: backlog-import, feature-plan, bug-report, features-triage, bugs-triage, features-next, bugs-next. Develop + verify: gitflow, feature-development, bug-fix, code-reviewer, database-reviewer, security-reviewer, spec-compliance-check, docs-sync, features-archive, bugs-archive, and the batch runners features-batch-development and bugs-batch-fix. Ship: commit, PR, review, merge and clean up with gitflow. Around the loop: features-status, bugs-status, backlog-report, backlog-forecast, backlog-cycle, decision-record, architecture-reviewer, product-scope-roaster, dependency-upgrade.](docs/loop-dark.svg#gh-dark-mode-only)

After the clean up, the next item starts again in the Backlog. The core skills run the loop; the review gate's reviewers, the proof (`spec-compliance-check`, `docs-sync`), the batch runners and the advisors are [extras](#extras-optional).
The middle of the loop (`feature-development`, `bug-fix`) commits nothing unless you ask: by default it leaves a verified, archived result uncommitted on a branch for you to review, and when you ask for commits (one at the end, or as the work goes) `gitflow` makes them. You commit it yourself otherwise; the ends of the loop (starting and syncing branches, pushing and opening the PR, tagging, cleaning up) belong to `gitflow`, which you invoke when you are ready. It never commits, pushes or opens a PR unless you ask, and it confirms before the first push of a branch, a tag and any deletion.

## Personal brain (separate, optional)

Not part of the backlog workflow: [`personal-brain/`](personal-brain/README.md) is a `brain` skill for your own long-term memory. It keeps what you work on with Claude as markdown notes in a folder (`$BRAIN_DIR`, else `~/brain`; a private git repository can share it between PCs), searches them when you refer to earlier work ("what did we decide about X?") and saves context when you ask ("save this to my brain"). An opt-in hook can save a summary of every session by itself. It installs for your user, not per project: `personal-brain/install.sh` (add `--auto-save` for the hook). It is not installed by the plugin or by `tools/install.py`.

## Extras (optional)

Install them when you want them: `python3 tools/install.py <repo> --extras` (or `--all`). The reviewers, `docs-sync`, `spec-compliance-check` and `dependency-upgrade` work out of the box from your `CLAUDE.md` and docs, and get sharper if you add review-check sections to your docs — see [docs/extras.md](docs/extras.md).

`code-reviewer`, `security-reviewer`, `database-reviewer`, `architecture-reviewer`, `product-scope-roaster`, `docs-sync`, `dependency-upgrade`, `spec-compliance-check`, `features-batch-development`, `bugs-batch-fix`.

## What changes between projects

The skills are the same in every project. What makes a reviewer check *your* stack is a section in your own docs. The two projects that run on the kit have identical `code-reviewer`, `security-reviewer` and `database-reviewer`; what differs is their `Code review checks`, `Security review checks` and `Database review checks` sections, between 260 and 1,100 lines each. The skill holds the method (workflow, severities, report format); the section holds the checks.

- **No section yet?** The reviewer still works, from its method and what your `CLAUDE.md` and `docs/` already say, and its report says that no project checks were found. A full-codebase sweep is the exception: it needs the `Full-codebase sweep layers` subsection of the section, and is not run without it.
- **How to start:** install the extras and review something, then add a section when a review misses something your project cares about. There is no need to write one up front.
- **What a section looks like:** one line saying what it covers, the project's own context and workflow, its wording of the severity levels, numbered checklists (`§1`, `§2`, ...; reports cite those numbers, so keep them stable), the known pitfalls of the project, and the sweep layers. Each reviewer reads its section from a fixed place: see the table in [docs/extras.md](docs/extras.md).
- **Examples:** the public project [jp-photo-manager](https://github.com/jpablodrexler/jp-photo-manager) has all of them: [`Security review checks`](https://github.com/jpablodrexler/jp-photo-manager/blob/develop/JPPhotoManagerWeb/docs/security.md), [`Database review checks`](https://github.com/jpablodrexler/jp-photo-manager/blob/develop/JPPhotoManagerWeb/docs/database.md) and [`Code review checks`](https://github.com/jpablodrexler/jp-photo-manager/blob/develop/JPPhotoManagerWeb/docs/frontend.md).
- **Skills for writing code in your stack** (an Angular or a Java developer skill, say) are not part of the kit. Both projects keep their own next to the kit's; the reviewers read their section, not those skills.

## Where things live

The skills share a few fixed locations, so every project that uses the kit looks the same: the backlog and its briefs in `docs/backlog/` (or [GitHub issues](shared/backlog-storage.md)), decisions in `docs/decisions/`, dated reports in `docs/reports/`, and reference docs in `docs/*.md` (`architecture.md`, `features.md`, `frontend.md`, `backend.md`, `database.md`, `security.md`). The full table is [`shared/conventions.md`](shared/conventions.md); [`docs/conventions.md`](docs/conventions.md) explains it, says which documents are mandatory (only `CLAUDE.md`) and which are optional, and shows a filled-in example. A project carries it as a `## Kit conventions` section in its `CLAUDE.md`, with a "Checked against" column that tells `docs-sync` what each doc is compared with; `docs-sync` checks the section and offers to add it.

## Adapting it

If your project fits the workflow, use it as is. If not, take ideas from the skills: fork the repo, or copy the `SKILL.md` files into `.claude/skills/` and edit them. They are plain markdown.

Everything is optional. `.backlog-kit.toml` at the repo root has four settings, all documented in [`backlog-kit.example.toml`](backlog-kit.example.toml): where the backlog is stored (`[backlog] storage`: `files`, the default, or [`github` issues](shared/backlog-storage.md)), the backlog folder (`[paths] backlog_dir`, default `docs/backlog`), the long-lived branches (`[git]`, default `develop` and `main`) and the devices the UI viewport check uses (`[viewports]`, default Galaxy S23 Ultra 384×824 and desktop 1920×1080).

## Requirements

Claude Code, git, Python 3.11+ for the helper scripts (standard library only). A [backlog in GitHub issues](#backlog-in-github-issues) needs the `gh` CLI. `gitflow` uses the `gh` CLI or the GitHub MCP tools on GitHub, the `glab` CLI on GitLab; on another host it prints the PR text and push command for you to run.

## Limitations

Pre-1.0 software, exercised on real repositories (see [In use](#in-use)) but not exhaustively. `gitflow` has been used against real git repositories and GitHub. With the backlog in GitHub issues, moving a file backlog over and reading it have run on two real projects; `save` and `set` have so far only run against the tests' fake GitHub. Subagent hand-backs are claims: the orchestrator spot-checks the important ones. `gitflow` assumes the git-flow layout (a `develop` integration branch and `main`) unless `.backlog-kit.toml` names other branches under `[git]` (the same branch twice for trunk-based development; see the [example](backlog-kit.example.toml)) and opens PRs on GitHub and merge requests on GitLab (other hosts get the PR text to open yourself). The story-point suggestion in `feature-plan` is a starting point: its [rubric](docs/estimation.md) was calibrated on two projects, and only the values `1`, `3` and `5` occurred in that data. A skill of the same name in your project shadows the kit's when you install by copying (the plugin namespaces them).

## For maintainers

[INSTALL.md](INSTALL.md) · [CONTRIBUTING.md](CONTRIBUTING.md) · [SECURITY.md](SECURITY.md) · [CHANGELOG.md](CHANGELOG.md) · [Releases](https://github.com/jpablodrexler/backlog-kit/releases) (one per version, with the changelog notes) · [DESIGN.md](DESIGN.md) (design) · [MIGRATING.md](MIGRATING.md) (replacing a project's own copies of these skills)

```
python3 tools/vendor.py --check
python3 -m unittest discover -s tests
python3 -m unittest discover -s personal-brain/tests
```

## License

MIT
