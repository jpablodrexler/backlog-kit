# personal-brain

A personal memory for Claude: a folder of markdown notes plus a `brain` skill that searches it and writes to it. Independent of the rest of backlog-kit.

```
~/brain/                    # your notes (data); its own private git repo, to share them between PCs
  INDEX.md                  # generated map of every note
  projects/<project>/*.md
  topics/  decisions/  people/  journal/  inbox/

~/.claude/skills/brain/     # the skill (code) — installed by install.sh
  SKILL.md
  scripts/brain.py          # search, recent, index, check (standard library only)
```

## Install

```
./install.sh                       # skill -> ~/.claude/skills/brain, folders -> the default brain location
BRAIN_DIR=~/Documents/brain ./install.sh    # another location (export it in your shell profile too)
```

Default location: `$BRAIN_DIR` if set, otherwise `~/brain`, on every platform. `brain.py where` shows what it resolved.

The skill lives in your user folder, so it works from any project. The brain is outside every project repo on purpose: it holds personal context. To keep history or share it between PCs, see [Git sync](#git-sync); without it the skill never commits.

**Moving from a OneDrive brain** (earlier versions used `<OneDrive>\brain` on Windows by default): copy that folder to `~/brain`, or clone your brain repository there; unset `BRAIN_DIR` if it still points into OneDrive; run `./install.sh` again so the installed skill is updated. The OneDrive copy is not touched: delete it yourself once the new one works.

## Use

- Recall: "¿qué decidimos sobre la autenticación de acme?" — Claude searches the brain and reads the notes before answering.
- Capture: "guarda esto en el brain" — Claude updates the existing note or creates one, appends to this machine's journal file (`journal/<date>-<machine>.md`), rebuilds the index and tells you what changed. Without being asked it only offers.
- Tidy: "revisa el brain" — runs `check` and fixes the mechanical problems.

## Git sync

Optional: the notes live in a **private** git repository that each PC commits, pulls and pushes. Create an empty private repository first, and keep the brain folder outside OneDrive, Dropbox and the like (syncing a `.git` folder that way can corrupt it).

```
# first PC
./install.sh --git-sync git@github.com:<you>/brain.git

# every other PC
git clone git@github.com:<you>/brain.git ~/brain
./install.sh --git-sync

./install.sh --no-git-sync                            # stop syncing; the repository stays
```

- A SessionStart hook syncs when a session opens, and the skill (and auto-save) syncs after writing notes. By hand: `python3 ~/.claude/skills/brain/scripts/brain.py sync`.
- git must be able to push without asking for a password (SSH key or a credential helper). `could not read Username ... terminal prompts disabled` means an HTTPS remote with no saved login: run `gh auth login` then `gh auth setup-git`, or use an SSH remote.
- A conflict is left in the file with git's markers; ask Claude to resolve it, or edit it and sync again. `INDEX.md` is rebuilt instead.
- Git keeps deleted text. If a credential ever gets saved, revoke it; deleting the line is not enough.

## Auto-save of each session

```
./install.sh --auto-save       # adds a SessionEnd hook to ~/.claude/settings.json
./install.sh --no-auto-save    # removes it
```

When a session ends, `scripts/session_end.py` reads the transcript (only what you and Claude said, not tool output), skips sessions with fewer than two of your messages, and starts a detached headless `claude -p` inside the brain folder. That run searches the brain, appends an entry to `journal/<date>.md` (marked with the session id, so a resumed session updates its entry), updates the project notes that deserve it, and rebuilds the index. Its tools are limited to Read, Write, Edit and `brain.py`; the only git it can run is `brain.py sync`.

Things to know:
- It needs the `claude` CLI on your PATH and uses your usage like any other `claude -p` call. `BRAIN_AUTOSAVE_MODEL=haiku` makes it cheaper.
- The session text is sent to the model to summarise it, as in any session. The prompt forbids saving credentials, but read the journal now and then.
- Progress and failures go to `<brain>/autosave.log` (with git sync it is committed like the notes).
- It runs on the machine where you use Claude Code, with its own `~/.claude`. A cloud session has no brain unless you attach its repository and point `BRAIN_DIR` at the clone; the hooks are not installed there.
- It is meant for the terminal CLI. If a session never ends cleanly (killed terminal), the hook may not fire; say "guarda esto" before closing.

## Tests

`python3 -m unittest discover -s tests`

## Limits

Search is keyword-based with weights (title, tags, summary, path, body) and ignores accents; it does not understand synonyms, so the skill has Claude try more than one term. If the brain grows to thousands of notes, an embeddings index can sit behind `brain.py search` without changing the skill.
