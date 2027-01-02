# Contributing

Issues and pull requests are welcome. The kit is deliberately small; the best contributions fix a wrong behaviour, a confusing sentence in a skill, or a case the scripts get wrong.

## Before you open a PR

```
python3 tools/vendor.py --check
python3 -m unittest discover -s tests
python3 -m unittest discover -s personal-brain/tests   # when you touch personal-brain/
```

- **The README diagram is generated.** Edit the table in `tools/diagram.py` and run `python3 tools/diagram.py` to rewrite `docs/loop.svg` (a new skill must be added to the table; a test fails otherwise).
- **Edit sources, not copies.** `lib/*.py` and `shared/*.md` are copied into the skills by `tools/vendor.py` (run it without `--check` after editing either).
- **A skill that reads or writes the backlog works with both storages.** Add it to `STORAGE` in `tools/vendor.py`, give its `SKILL.md` the "Backlog storage" paragraph the others have, and have its scripts locate the backlog with `backlog_kit.backlog_path`.
- **Skills are markdown.** Keep a skill free of stack-specific words (the tests enforce it) and keep the no-commit promise: only `gitflow` may push, open a PR or tag. Skills other than `gitflow` carry the line `**Never run `git commit`, `git push` or open a PR.**`
- **New settings need a reason.** The kit has four groups (`[paths] backlog_dir`, `[backlog]`, `[git]` and `[viewports]`). Prefer a sentence in a skill that tells Claude to ask or to look at the project's docs.
- **`personal-brain/` follows its own rules.** It is a user-level skill outside `skills/` and `extras/`, so the kit's lint (no-commit line, stack words, installer) does not apply; its script is standard library only and never runs git.
- **Describe the change** in `CHANGELOG.md` (version bump in `.claude-plugin/plugin.json`).

## Reporting a problem

Say which skill, what you asked, what Claude did, and what you expected. A copy of the signal line or the report the skill produced helps most. For anything security-related see [SECURITY.md](SECURITY.md).
