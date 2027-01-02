# Replacing a project's own workflow skills with backlog-kit

For a repository that already has its own copies of these skills (for example a project that grew its own `feature-plan` or `bug-fix`). Nothing here edits your repository for you; `tools/migrate_check.py` only reads.

If you are starting a new project, you do not need this page: install the kit and talk to Claude ([INSTALL.md](INSTALL.md)).

## What is replaced, what stays yours

The kit replaces the skills with the same names: the planning family (`feature-plan`, `features-next`, `features-status`, `features-archive`, `bug-report`, `bugs-next`, `bugs-status`, `bugs-archive`), `decision-record`, `feature-development`, `bug-fix`, `gitflow`, and the extras you choose to install (`code-reviewer`, `security-reviewer`, `database-reviewer`, `architecture-reviewer`, `product-scope-roaster`, `docs-sync` — called `web-docs-sync` in one source project —, `spec-compliance-check`, `dependency-upgrade`, `features-batch-development`, `bugs-batch-fix`). Your stack skills, `openspec-*` skills and anything else in `.claude/skills/` stay.

What the replaced skills knew about your stack does not disappear. Test, build and E2E commands are found by the pipelines in your `CLAUDE.md` and build manifest. The optional extras read their checklists from sections of your own docs (see [docs/extras.md](docs/extras.md)).

## Steps

Run these from a clean working tree, on a branch.

1. **Look first:** `python3 /path/to/backlog-kit/tools/migrate_check.py <repo>` lists the project skills to delete, the files that still mention them, the `.backlog-kit.toml` you need (if any), whether OpenSpec is there, and whether the integration branch (`develop`, or `[git] integration_branch`) already has the kit's skills.
2. **Optional project checks.** Put the checklists your extras should use into sections of your docs (see [docs/extras.md](docs/extras.md)), or start with none: the extras then work from `CLAUDE.md` and your docs.
3. **Settings, if you need any.** `.backlog-kit.toml` is optional: where the backlog is kept (`[backlog] storage`: files, the default, or [GitHub issues](shared/backlog-storage.md#moving-a-project-from-files-to-issues)), the backlog folder (default `docs/backlog`), the long-lived branches (`[git]`: `integration_branch` default `develop`, `production_branch` default `main`, and the PR `host`; set both branches to `main` if you work trunk-based) and the viewport check devices. See `backlog-kit.example.toml` and [INSTALL.md](INSTALL.md).
4. **Delete the project skills, then install the kit's.**
   ```
   git rm -r .claude/skills/<each skill from step 1>
   python3 /path/to/backlog-kit/tools/install.py <repo>             # the core
   python3 /path/to/backlog-kit/tools/install.py <repo> --extras    # plus the optional extras
   ```
   Use `--only a,b,c` to take a subset. If you keep a project skill of the same name (for example your own `architecture-reviewer`), leave it out of the install.
5. **Fix the references** the check listed: skills or docs citing a removed skill name, an index of skills (a `manifest.json`), README mentions. Reviewer section numbers (§N) now live in your project notes, if you kept them.
6. **Get the migration into the integration branch (`develop` unless `[git]` says otherwise) before the first real run.** `feature-development` and `bug-fix` cut their branch from it, so a migration that only exists on its own branch disappears on the new branch and the old skills come back. Merge it first, or cut the work branch from the migration branch and pass `--skip-branch-setup`.
7. **Verify.** From the repository root:
   ```
   python3 .claude/skills/features-status/scripts/status_report.py .
   python3 .claude/skills/bugs-status/scripts/status_report.py .
   python3 .claude/skills/features-next/scripts/rank_features.py .
   python3 .claude/skills/bugs-next/scripts/rank_bugs.py .
   ```
   They should print your real counts. Then ask Claude for the next feature, and run a small `bug-fix` end to end.

## What behaves differently

Where projects' own versions differ, the kit follows one choice; none of it is a setting.

- `gitflow` commits only when you ask (its `commit` action, or `--commit` on the pipelines); otherwise you commit your own work. `finish` pushes and opens the PR with confirmations before the first push of a branch.
- Tests, E2E, build, database and security reviews and the viewport check are optional phases inside the pipelines, not project files; a phase that does not apply is skipped with a stated reason.
- `Schema Change`, the P0–P3 / story points 1/2/3/5/8/13 / S1–S4 scales, the branch prefixes (`feature/`, `fix/`, …) and OpenSpec's location are fixed; the base branches are the `[git]` settings.
- `bugs-next` reads whether a fix needs a schema change from a `- **Schema change:** yes` line in the bug's details file.

## Moving existing briefs to the user-story format (0.4.0)

0.4.0 writes new briefs as user stories (`feature-plan`). Older one-paragraph briefs keep working: nothing reads them differently, and `features-status` only checks briefs that already use the story shape. Converting them is optional and is done per project, never by the installer.

1. **Convert the brief of every feature, implemented or not**, so the whole backlog reads the same way. Start with the rows still in `features-planned.md` whose `SDD Artifacts` is `⬜ Pending` (their brief is the input of the next `openspec-propose`), then the other planned rows, then the implemented ones. A converted implemented brief records what was delivered: its acceptance criteria describe the shipped behaviour (draw them from the archived OpenSpec specs where they exist, and check them against the code or `docs/features.md` when they do not).
2. **Keep every fact.** The old paragraph becomes `## Technical notes` word for word (trimmed of what the story now says). Where a change already has OpenSpec artifacts (`openspec/changes/<name>/specs`), draw the acceptance criteria from its scenarios (`WHEN`/`THEN` become `when`/`then`) instead of inventing them; otherwise derive them from the paragraph and mark anything inferred for the author's review. Role: a concrete persona from the product. `## Definition of Done`: "None" unless the paragraph named a feature-specific completion item.
3. **Rewrite the `Summary` cell of planned rows** from the new "I want … so that …" clause (at most 250 characters, no pipes, no links); implemented rows have no Summary column, so there is nothing to convert there. Nothing else in the table changes: the file name, the H1 and the `[brief]` link stay, so `features-status` stays clean.
4. **Review and check.** One branch for the whole conversion (`doc/` in git-flow), reviewed before merging; then run `status_report.py`: a converted brief with no `- ACn:` line is flagged as advisory.
5. **Write the Definition of Done.** Run `feature-plan` once and accept the offer, or create `<backlog>/definition-of-done.md` by hand: a `- [ ]` checklist every feature must meet (the phases of your workflow are a good start).

## Moving effort sizes to story points (0.5.0)

0.5.0 measures Effort in story points (`1`, `2`, `3`, `5`, `8`, `13`) instead of S/M/L/XL. The column keeps its name, `Effort`. A backlog that still uses sizes keeps working (`features-status` counts S=1, M=3, L=5, XL=8), but new rows should use points, so convert the existing ones once:

```
python3 /path/to/backlog-kit/tools/effort_to_points.py <repo> --dry-run   # report only
python3 /path/to/backlog-kit/tools/effort_to_points.py <repo>             # rewrite
```

It converts the Effort cells of both `features-planned.md` and `features-implemented.md` by header name (S=1, M=3, L=5, XL=8), leaves any value that is already a number, replaces the Effort line of the Column legend, and changes nothing else; a second run is a no-op. Skills or scripts of your own that read the Effort column as a size (a Gantt chart, for example) need the same change.

## Estimating with the rubric and anchors (0.7.0)

Nothing to migrate: 0.7.0 only changes how `feature-plan` calculates its story-point suggestion (see [docs/estimation.md](docs/estimation.md)). To make the suggestion fit your project, add `<backlog>/estimation-anchors.md` with a few finished features as examples of each value you use (`1`, `3`, `5`, …), each with the one reason it belongs there. The file is optional and the kit never creates it.

## Rolling back

`git revert` the migration commit: the deleted skills come back; `.backlog-kit.toml` goes away.
