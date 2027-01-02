#!/usr/bin/env python3
"""
Make every skill self-contained by copying the shared sources into it.

A skill must work when installed alone (copied into .claude/skills/ without the
rest of the kit), so it can't import from a sibling `lib/` or read a sibling
`shared/` folder. The single sources of truth stay in `lib/` and `shared/`; this
tool writes marked copies into each skill, and `--check` (run in CI and by the
test suite) fails if any copy has drifted or is missing. Edit the sources, never
the copies.

    python3 tools/vendor.py           # write / refresh every copy
    python3 tools/vendor.py --check   # exit 1 if any copy is stale or missing
"""
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
SKILLS = KIT / "skills"
EXTRAS = KIT / "extras"


def skill_dir(name):
    return EXTRAS / name if (EXTRAS / name).is_dir() else SKILLS / name

CORE = ["feature-plan", "features-next", "features-status", "bug-report",
        "bugs-next", "bugs-status", "decision-record"]          # scripts need the config/table lib
WORK = ["bug-fix", "feature-development"]                      

STORAGE = ['backlog-cycle', 'backlog-forecast', 'backlog-import', 'backlog-report', 'bug-fix', 'bug-report', 'bugs-archive', 'bugs-next', 'bugs-status', 'bugs-triage', 'feature-development', 'feature-plan', 'features-archive', 'features-next', 'features-status', 'features-triage', 'bugs-batch-fix', 'features-batch-development']  # skills that read or write the backlog

LIB_FOR = {
    "backlog_sync.py": STORAGE,
    "backlog_kit.py": STORAGE + CORE + ["features-archive", "backlog-report", "bugs-triage", "backlog-import", "features-triage", "backlog-forecast", "backlog-cycle"],
    "gitread.py": [*STORAGE, "gitflow", "backlog-report", "features-triage", "backlog-forecast", "backlog-cycle"],
    "backlog_history.py": [*STORAGE, "backlog-report", "backlog-forecast", "backlog-cycle"],
    "backlog_forecast.py": ["backlog-forecast", "backlog-cycle"],
    "backlog_cycles.py": ["backlog-forecast", "backlog-cycle"],
}

SHARED_FOR = {
    "conventions.md": ["docs-sync"],
    "review-gate.md": WORK,
    "long-runs.md": WORK,
    "backlog-storage.md": STORAGE,
}


def marked(src, text):
    note = f"VENDORED from {src} — do not edit here; edit the source and run `python3 tools/vendor.py`."
    if src.endswith(".py"):
        lines = text.split("\n", 1)
        if lines[0].startswith("#!"):
            return lines[0] + "\n# " + note + "\n" + (lines[1] if len(lines) > 1 else "")
        return "# " + note + "\n" + text
    return f"<!-- {note} -->\n" + text


def expected():
    out = {}
    for name, skills in LIB_FOR.items():
        text = (KIT / "lib" / name).read_text(encoding="utf-8")
        for s in dict.fromkeys(skills):
            out[skill_dir(s) / "scripts" / name] = marked(f"lib/{name}", text)
    for md in sorted((KIT / "shared").glob("*.md")):
        text = md.read_text(encoding="utf-8")
        for s in dict.fromkeys(SHARED_FOR[md.name]):
            out[skill_dir(s) / "reference" / md.name] = marked(f"shared/{md.name}", text)
    return out


def main():
    check = "--check" in sys.argv[1:]
    stale = []
    for path, text in expected().items():
        current = path.read_text(encoding="utf-8") if path.is_file() else None
        if current != text:
            stale.append(path)
            if not check:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
    rel = [str(p.relative_to(KIT)) for p in stale]
    if check:
        if rel:
            print("stale or missing vendored copies (run `python3 tools/vendor.py`):\n  " + "\n  ".join(rel))
            sys.exit(1)
        print("vendored copies are up to date")
    else:
        print(f"updated {len(rel)} file(s)" + ("\n  " + "\n  ".join(rel) if rel else ""))


if __name__ == "__main__":
    main()
