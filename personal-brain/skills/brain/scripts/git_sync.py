"""Opt-in git sync for the brain (`brain.py sync`).

A brain is synced only when its own folder is a git repository with `brain.sync=true` in its
local git config, so each PC opts in by itself. One sync = commit, fetch, merge, push.
It never rebases, force-pushes or discards a side of a conflict.
"""
import os
import socket
import subprocess
from datetime import datetime

# the auto-save log travels with the notes; "union" keeps both PCs' lines instead of conflicting
ATTRIBUTES = ("* text=auto eol=lf", "autosave.log merge=union")
TIMEOUT = 20


class SyncError(Exception):
    pass


def git(root, *args, ok=True):
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}      # never wait for a password
    env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
    try:
        p = subprocess.run(["git", "-C", str(root), "-c", "core.quotepath=false", *args], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", env=env, timeout=TIMEOUT)
    except FileNotFoundError:
        raise SyncError("git is not installed or not on PATH")
    except subprocess.TimeoutExpired:
        raise SyncError(f"git {args[0]} timed out after {TIMEOUT}s")
    if ok and p.returncode:
        raise SyncError(f"git {args[0]} failed: {(p.stderr or p.stdout).strip()}")
    return p


def enabled(root):
    # .git must be in the brain folder itself: never commit into a repository that merely contains it
    return (root / ".git").exists() and git(root, "config", "--local", "--get", "brain.sync", ok=False).stdout.strip() == "true"


def enable(root, remote=None):
    if not root.is_dir():
        raise SyncError(f"no brain at {root}: run `brain.py init` or clone your brain repository there")
    if not (root / ".git").exists():
        git(root, "init", "-q")
        git(root, "symbolic-ref", "HEAD", "refs/heads/main")
    if remote:
        have = "origin" in git(root, "remote").stdout.split()
        git(root, "remote", "set-url" if have else "add", "origin", remote)
    f = root / ".gitattributes"
    old = f.read_text(encoding="utf-8").splitlines() if f.is_file() else []
    new = [l for l in ATTRIBUTES if l not in old]
    if new:
        f.write_text("\n".join(old + new) + "\n", encoding="utf-8")
    git(root, "config", "--local", "brain.sync", "true")


def disable(root):
    if (root / ".git").exists():
        git(root, "config", "--local", "--unset", "brain.sync", ok=False)


def unmerged(root):
    return git(root, "diff", "--name-only", "--diff-filter=U").stdout.splitlines()


def has_markers(path):
    if not path.is_file():
        return False
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return any(l.startswith("<<<<<<< ") for l in lines) and any(l.startswith(">>>>>>> ") for l in lines)


def conflict_error(files):
    return SyncError("merge conflict in " + ", ".join(files) + ". Edit each file to keep what is right from "
                     "both sides, remove the <<<<<<< ======= >>>>>>> markers, then run `brain.py sync` again")


def commit(root):
    git(root, "add", "-A")
    merging = git(root, "rev-parse", "-q", "--verify", "MERGE_HEAD", ok=False).returncode == 0
    if merging or git(root, "diff", "--cached", "--quiet", ok=False).returncode:
        git(root, "commit", "-q", "-m", f"brain: {socket.gethostname()} {datetime.now():%Y-%m-%d %H:%M}")
        return True
    return False


def sync(root, reindex):
    """Commit local notes, merge the remote's, push. -> a one-line report. `reindex` rebuilds INDEX.md."""
    pending = [f for f in unmerged(root) if has_markers(root / f)]
    if "INDEX.md" in pending:                     # generated: rebuilding it resolves it
        reindex()
        pending.remove("INDEX.md")
    if pending:
        raise conflict_error(pending)
    done = ["committed"] if commit(root) else []
    if "origin" not in git(root, "remote").stdout.split():
        return "brain sync: " + (done[0] if done else "nothing to do") + " (no remote: local history only)"
    branch = git(root, "symbolic-ref", "--short", "HEAD").stdout.strip()
    for attempt in (1, 2):                        # twice: the other PC may push between our fetch and push
        git(root, "fetch", "-q", "origin")
        upstream = f"refs/remotes/origin/{branch}"
        if git(root, "rev-parse", "-q", "--verify", upstream, ok=False).returncode == 0:
            before = git(root, "rev-parse", "-q", "--verify", "HEAD", ok=False).stdout.strip()
            merge = git(root, "merge", "--no-edit", "-q", upstream, ok=False)
            if merge.returncode:
                files = unmerged(root)
                if not files:
                    raise SyncError(f"git merge failed: {(merge.stderr or merge.stdout).strip()}. If the remote already had "
                                    "notes, clone it into a new brain folder and copy your local notes into it")
                if files != ["INDEX.md"]:
                    raise conflict_error(files)
            if before != git(root, "rev-parse", "-q", "--verify", "HEAD", ok=False).stdout.strip() or merge.returncode:
                reindex()
                commit(root)
                done.append("pulled")
        if git(root, "rev-parse", "-q", "--verify", "HEAD", ok=False).returncode:
            return "brain sync: nothing to do"
        ahead = git(root, "rev-list", "--count", f"{upstream}..HEAD", ok=False)
        if ahead.returncode == 0 and ahead.stdout.strip() == "0":
            break
        push = git(root, "push", "-q", "-u", "origin", branch, ok=False)
        if push.returncode == 0:
            done.append("pushed")
            break
        if attempt == 2:
            raise SyncError(f"committed locally, but git push failed: {push.stderr.strip()}")
    return "brain sync: " + (", ".join(dict.fromkeys(done)) or "up to date")
