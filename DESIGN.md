# backlog-kit — design

How the kit is put together and why. The history of each release is in [CHANGELOG.md](CHANGELOG.md).

## Goal

A small set of skills that takes a feature or a bug from idea to a verified, archived result, keeps the backlog as markdown files (or, if the project says so, GitHub issues), follows git-flow, and works on a small project without writing guides or configuration. It is a supervised pipeline, not an autonomous factory: every run starts from a request in a Claude Code session, and the result is left for the user to review. If a project does not fit, the skills are plain markdown to fork or copy and edit.

## Shape

- **Core (`skills/`):** planning (`feature-plan`, `features-next`, `features-status`, `features-archive`, `bug-report`, `bugs-next`, `bugs-status`, `bugs-archive`), `backlog-report`, `backlog-forecast`, `backlog-cycle`, `bugs-triage`, `features-triage`, `backlog-import`, `decision-record`, the two pipelines (`feature-development`, `bug-fix`) and `gitflow`.
- **Extras (`extras/`):** the reviewers, `docs-sync`, `dependency-upgrade`, `spec-compliance-check` and the two batch runners. Installed on request (`tools/install.py --extras`).
- **Scripts (`lib/`, `skills/*/scripts`):** ranking, status counts, table checks and ids. Mechanics are code; judgment is Claude. They are standard library only and read-only, except `backlog_sync.py`, which writes GitHub issues. `lib/` is the single source and `tools/vendor.py` copies it into each skill so every skill works installed alone.
- **Personal brain (`personal-brain/`, 1 skill):** outside the kit on purpose. It serves one person's long-term memory, not a project's backlog: it installs per user (`~/.claude/skills`), keeps its data outside every repo (`$BRAIN_DIR`, else `~/brain`), and has its own installer and tests. Notes are markdown with a `title` and `summary` front matter; `brain.py` searches and indexes them (keyword scoring, accent-insensitive) and Claude does the writing. It keeps the no-commit promise, with one opt-in exception: git sync (`brain.py sync`) commits, merges and pushes the brain's own repository, never rebasing, force-pushing or discarding a side. Auto-save is an opt-in `SessionEnd` hook that starts a detached headless `claude -p` with a narrow tool allowlist and a recursion guard.
- **State:** markdown by default. `<backlog>/features-planned.md`, `features-implemented.md`, `bugs-open.md`, `bugs-fixed.md`, one brief per item under `features/` and `bugs/`. No database, no service. With `[backlog] storage = "github"` the items are issues instead.

## Rules the skills keep

- **Nothing is committed unless the user asks.** Only `gitflow` pushes, opens a PR or tags, with the confirmations of the original skills (first push of a branch, tag, delete). Lint tests enforce it for the others.
- **Subagents report back with a signal line** (`REPRO: DONE`, `TESTS: PASS`, …), in the final text of their response; a missing signal is treated as blocked and the orchestrator checks the working tree before anything is re-run.
- **Confirmations stay in the orchestrator's context** (bug or feature selection, credentials, decision points); they are never delegated to a subagent.
- **Optional phases are skipped with a reason**, never silently: tests, E2E and build in the pipelines, database/security reviews and the viewport check inside the fix/implement phase, the version bump and regression suite in a release.
- **Credentials:** a skill never reads a credentials file and never puts credentials in a prompt; it asks how the test account is provided.
- **Fixed vocabulary:** priorities P0–P3, efforts in story points (1/2/3/5/8/13), severities S1–S4, bug prefix `BUG`, branch names `feature/`, `fix/`, base `develop`. None of it is a setting.
- **Estimates follow a rubric, and the user decides.** `feature-plan` suggests story points from reach, breadth, schema change, novelty and familiarity, and the user can always override. The scale is ordinal, not proportional. The factors were chosen by testing them against two finished backlogs; see [docs/estimation.md](docs/estimation.md). A project may add `<backlog>/estimation-anchors.md` with finished features as reference examples.
- **OpenSpec is optional.** With an `openspec/` folder the pipelines use it; without one, the feature brief is the spec.

## Backlog in GitHub issues

Chosen per project, and then exclusive: the issues are the only source. A first version generated the markdown files from the issues and pushed edits back; it was dropped, because two copies can disagree and the skills could read a stale one.

- **Scripts read issues into memory.** `backlog_kit.backlog_path` returns a folder that looks like the backlog but lives in memory, so ranking, status and forecast code is shared by both storages. A skill reads and writes through `backlog_sync.py` (`show`, `template`, `save`, `set`), told so by a paragraph in its `SKILL.md` and by `reference/backlog-storage.md`.
- **The issue number is the id**, so two people planning at once cannot take the same one. A migrated item keeps its old id as `Previous id`, which commits and documents still use.
- **No row repeats the issue:** its table follows from open or closed, and a feature's change name is its title.
- **A pending item's status is GitHub's, not a row**: the issue status for `In progress`, a label for a bug's `Won't fix` and `Cannot reproduce`. A repository without issue statuses keeps the row.
- **An issue stores no id and no file name**: both follow from its number, so titles and headings carry none either, and a new item is written once unless it names another new one.
- **A changed issue is not overwritten:** a draft records the issue's version, and `save` reports a conflict.
- **Issue text is untrusted until the author is checked:** only issues opened by an owner, member or collaborator are read, and `@` names and `#` numbers are stored so that they notify and link nobody by accident.

## Extras and project knowledge

The reviewers, `docs-sync`, `spec-compliance-check` and `dependency-upgrade` need to know the stack. The skill holds the frame (workflow, severities, report format); the stack-specific knowledge lives in named sections of the project's own docs (`Architecture review checks`, `Code review checks`, `Dependency upgrade checks`, …). With none, the skill works from `CLAUDE.md` and the docs and says so in its report. See [docs/extras.md](docs/extras.md).

## Origin

The skills were converted from the workflow skills of two real projects, keeping their text wherever the stack allows; the pipelines' phases, the architecture reviewer and the roaster were rewritten freely afterwards.

## Tests

`python3 -m unittest discover -s personal-brain/tests` covers the brain: search ranking, default folder per platform, the index and check, the auto-save hook and its installer.

`python3 -m unittest discover -s tests` checks: frontmatter and author on every skill, no stack words in skills/scripts, the no-commit promise, gitflow's confirmations, script behaviour on fixture backlogs, vendored copies in sync (`tools/vendor.py --check`).
