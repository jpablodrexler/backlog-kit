"""backlog_sync against an in-memory GitHub: a file backlog goes to issues and comes back the same."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

import backlog_kit as bk   # noqa: E402
import backlog_sync as bs  # noqa: E402

PLANNED = """# Planned Features

## Feature List

| # | Change name | Priority | Summary | Brief |
| - | --- | --- | --- | --- |
| 2 | `two` | P1 | Uses a \\| pipe, see #7 and @someone. | [brief](features/002-two.md) |

## Column legend

- **Priority**: `P0`
"""
DONE = """# Implemented Features

## Feature List

| # | Change name | Priority | Details |
| - | --- | --- | --- |
| 1 | `one` | P2 | [brief](features/001-one.md) · archived 2026-01-02 |
"""
OPEN = """# Open Bugs

## Bug List

| Bug ID | Severity | Status | Summary |
| --- | --- | --- | --- |
| [BUG-002](bugs/BUG-002.md) | S3 | 🚫 Won't fix | Nope. |
"""
FIXED = """# Fixed Bugs

## Bug List

| Bug ID | Severity | Fixed | Summary |
| --- | --- | --- | --- |
| [BUG-001](bugs/BUG-001.md) | S1 | 2026-01-03 | Broke. |
"""
BRIEF = "# Feature 2 — two\n\nAsk @angular/core about #12 (PR #77). Code: `@if` and `#3`.\n\n```\n@Component #4\n```"


class FakeGitHub:
    def __init__(self):
        self.issues, self.labels, self.clock = {}, set(), 0

    def __call__(self, args, payload=None, tries=8):
        method, url = (args[1], args[2]) if args[0] == "-X" else ("GET", args[0])
        self.clock += 1
        if "/labels" in url:
            if method == "POST":
                self.labels.add(payload["name"])
            return [{"name": n} for n in sorted(self.labels)]
        if method == "GET":
            label = url.split("labels=")[1].split("&")[0]
            page = int(url.split("&page=")[1])
            found = [dict(i) for i in self.issues.values() if label in i["labels"]]
            return found[(page - 1) * 100:page * 100]
        if method == "POST":
            n = len(self.issues) + 1
            self.issues[n] = {"number": n, "state": "open", "author_association": "OWNER", **payload}
        else:
            n = int(url.rsplit("/", 1)[1])
            self.issues[n].update(payload)
        self.issues[n]["updated_at"] = str(self.clock)
        return dict(self.issues[n])


class SyncTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.b = self.root / "docs/backlog"
        (self.b / "features").mkdir(parents=True)
        (self.b / "bugs").mkdir()
        (self.root / ".backlog-kit.toml").write_text('[backlog]\nstorage = "github"\nrepo = "o/r"\n')
        self.files = {"features-planned.md": PLANNED, "features-implemented.md": DONE,
                      "bugs-open.md": OPEN, "bugs-fixed.md": FIXED,
                      "features/001-one.md": "# Feature 1 — one\n\nText.\n", "features/002-two.md": BRIEF + "\n",
                      "bugs/BUG-001.md": "# BUG-001 — It broke\n", "bugs/BUG-002.md": "# BUG-002 — Nope\n"}
        for name, text in self.files.items():
            (self.b / name).write_text(text, encoding="utf-8")
        self.hub = FakeGitHub()
        self.real, bs.gh = bs.gh, self.hub
        self.addCleanup(setattr, bs, "gh", self.real)
        self.cfg = bk.load_config(self.root)

    def issue(self, title_start):
        return next(i for i in self.hub.issues.values() if i["title"].startswith(title_start))

    def test_migrate_then_pull_gives_the_same_files(self):
        out = bs.migrate(self.root, self.cfg, delay=0)
        self.assertEqual(out["created"], 4)
        self.assertEqual({i["labels"][0] for i in self.hub.issues.values()}, {"feature", "bug"})
        self.assertEqual(self.issue("Feature 2")["state"], "open")
        self.assertEqual(self.issue("Feature 1")["state_reason"], "completed")
        self.assertEqual(self.issue("BUG-001: It broke")["state"], "closed")
        self.assertEqual(self.issue("BUG-002")["state_reason"], "not_planned")
        for name in self.files:
            if "/" in name or name.endswith(".md"):
                (self.b / name).unlink()
        bs.pull(self.root, self.cfg, force=True)
        for name, text in self.files.items():
            self.assertEqual((self.b / name).read_text(encoding="utf-8"), text, name)

    def test_two_bugs_that_share_an_id_get_an_issue_each(self):
        path = self.b / "bugs-fixed.md"
        path.write_text(path.read_text() + "| [BUG-001](bugs/BUG-001.md) | S4 | 2026-01-09 | Other. |\n")
        shared = "# BUG-001 — It broke\n\nA.\n\n# BUG-001 — Another one\n\nB.\n"
        (self.b / "bugs/BUG-001.md").write_text(shared)
        self.assertEqual(bs.migrate(self.root, self.cfg, delay=0)["created"], 5)
        self.assertIn("B.", self.issue("BUG-001: Another one")["body"])
        self.assertNotIn("A.", self.issue("BUG-001: Another one")["body"])
        before = path.read_text()
        bs.pull(self.root, self.cfg, force=True)
        self.assertEqual(path.read_text(), before)
        self.assertEqual((self.b / "bugs/BUG-001.md").read_text(), shared)

    def test_migrate_again_changes_nothing(self):
        bs.migrate(self.root, self.cfg, delay=0)
        out = bs.migrate(self.root, self.cfg, delay=0)
        self.assertEqual((out["created"], out["updated"], out["unchanged"]), (0, 0, 4))

    def test_nobody_is_mentioned_and_code_is_left_alone(self):
        bs.migrate(self.root, self.cfg, delay=0)
        body = self.issue("Feature 2")["body"]
        self.assertIn("@<!--bk-->angular/core", body)
        self.assertIn("#<!--bk-->12", body)
        self.assertIn("PR #77", body)
        self.assertIn("`@if`", body)
        self.assertIn("@Component #4", body)

    def test_links_work_from_the_issue_page(self):
        path = self.b / "features-implemented.md"
        path.write_text(path.read_text().replace("(features/001-one.md) ·",
                                                 "(features/001-one.md) · [spec](../../openspec/p.md) ·"))
        brief = self.b / "features/001-one.md"
        brief.write_text("# Feature 1 — one\n\nSee [two](002-x.md), [bug](../bugs/BUG-001.md) and "
                         "[two](features/002-two.md).\n")
        before = (path.read_text(), brief.read_text())
        bs.migrate(self.root, self.cfg, delay=0)
        body = self.issue("Feature 1")["body"]
        self.assertIn("brief<!--bk-link:features/001-one.md-->", body)
        self.assertIn("[spec](https://github.com/o/r/blob/develop/openspec/p.md#bk)", body)
        two = self.issue("Feature 2")["number"]
        self.assertIn(f"https://github.com/o/r/issues/{two}#bk:features/002-two.md", body)
        bs.pull(self.root, self.cfg, force=True)
        self.assertEqual((path.read_text(), brief.read_text()), before)

    def test_items_named_in_the_text_link_to_their_issues(self):
        brief = self.b / "features/001-one.md"
        text = "# Feature 1 — one\n\nBefore BUG-002, after feature 2 and `two` (#2); not `BUG-001`, not Feature 9.\n"
        brief.write_text(text)
        bs.migrate(self.root, self.cfg, delay=0)
        body = self.issue("Feature 1")["body"]
        url = "https://github.com/o/r/issues/"
        bug, two = self.issue("BUG-002")["number"], self.issue("Feature 2")["number"]
        self.assertIn(f"[BUG-002]({url}{bug}#bk-ref)", body)            # made after this one: the second pass
        self.assertIn(f"[feature 2]({url}{two}#bk-ref)", body)
        self.assertIn(f"`two` ([#<!--bk-->2]({url}{two}#bk-ref))", body)
        self.assertIn("`BUG-001`, not Feature 9", body)
        self.assertIn("# Feature 1 — one", body)                        # never itself
        self.assertEqual(bs.migrate(self.root, self.cfg, delay=0)["unchanged"], 4)
        bs.pull(self.root, self.cfg, force=True)
        self.assertEqual(brief.read_text(), text)

    def test_dependencies_are_links_between_the_issues(self):
        path = self.b / "features-planned.md"
        path.write_text(path.read_text() + "\n## Dependencies\n\n### Hard implementation dependencies\n\n"
                        "**Feature 2 → Feature 1** (done)\n")
        bs.migrate(self.root, self.cfg, delay=0)
        one, two = self.issue("Feature 1")["number"], self.issue("Feature 2")["number"]
        url = "https://github.com/o/r/issues/"
        self.assertIn(f"- Depends on (hard): [Feature 1: one]({url}{one})", self.issue("Feature 2")["body"])
        self.assertIn(f"- Needed by (hard): [Feature 2: two]({url}{two})", self.issue("Feature 1")["body"])
        for issue in self.hub.issues.values():                  # a signature added by the environment
            issue["body"] += "\n\n---\n_Generated by [Claude Code](https://claude.ai/code)_"
        self.assertEqual(bs.migrate(self.root, self.cfg, delay=0)["unchanged"], 4)
        brief = (self.b / "features/002-two.md").read_text()
        bs.pull(self.root, self.cfg, force=True)
        self.assertEqual((self.b / "features/002-two.md").read_text(), brief)
        path.write_text(path.read_text().replace("**Feature 2 → Feature 1** (done)", "none"))
        out = bs.push(self.root, self.cfg, delay=0)
        self.assertEqual(sorted(out["updated"]), ["feature 1", "feature 2"])
        self.assertNotIn("Depends on", self.issue("Feature 2")["body"])

    def test_a_fix_order_note_goes_on_both_bugs(self):
        path = self.b / "bugs-open.md"
        path.write_text(path.read_text() + "\n## Recommended fix order\n\n- BUG-002 — nope; fix it together with BUG-001\n")
        bs.migrate(self.root, self.cfg, delay=0)
        one, two = self.issue("BUG-001")["number"], self.issue("BUG-002")["number"]
        url = "https://github.com/o/r/issues/"
        self.assertIn(f"together with [BUG-001]({url}{one}#bk-ref)", self.issue("BUG-002")["body"])
        self.assertIn(f"- Related (fix order): [BUG-002]({url}{two})", self.issue("BUG-001")["body"])

    def test_dependency_history_of_delivered_features_is_shown(self):
        path = self.b / "features-implemented.md"
        path.write_text(path.read_text() + "\n## Dependencies (Historical)\n\n### Implementation notes\n\n"
                        "**Feature 1 → Features 2 + 7** (resolved)\n\nIt reuses the dialog.\n")
        before = path.read_text()
        bs.migrate(self.root, self.cfg, delay=0)
        body = self.issue("Feature 1")["body"]
        two = self.issue("Feature 2")["number"]
        self.assertIn(f"- Depends on: [Feature 2: two](https://github.com/o/r/issues/{two})", body)
        self.assertIn("- Depends on: Feature 7", body)
        self.assertIn("- It reuses the dialog.", body)
        bs.pull(self.root, self.cfg, force=True)
        self.assertEqual(path.read_text(), before)          # the history stays in the file

    def test_push_closes_an_archived_feature_and_creates_a_new_bug(self):
        bs.migrate(self.root, self.cfg, delay=0)
        bs.pull(self.root, self.cfg)
        planned, done = self.b / "features-planned.md", self.b / "features-implemented.md"
        planned.write_text("\n".join(ln for ln in planned.read_text().split("\n") if "`two`" not in ln))
        done.write_text(done.read_text() + "| 2 | `two` | P1 | [brief](features/002-two.md) · archived 2026-02-01 |\n")
        bugs = self.b / "bugs-open.md"
        bugs.write_text(bugs.read_text() + "| [BUG-003](bugs/BUG-003.md) | S2 | ⬜ Open | New. |\n")
        (self.b / "bugs/BUG-003.md").write_text("# BUG-003 — New\n")
        with self.assertRaises(bs.SyncError):
            bs.pull(self.root, self.cfg)                    # would lose the changes
        out = bs.push(self.root, self.cfg, delay=0)
        self.assertEqual((out["created"], out["updated"], out["conflicts"]), (["bug BUG-003"], ["feature 2"], []))
        self.assertEqual(self.issue("Feature 2")["state"], "closed")
        self.assertEqual(self.issue("BUG-003")["state"], "open")
        self.assertEqual(bs.push(self.root, self.cfg, delay=0)["updated"], [])

    def test_a_change_on_both_sides_is_a_conflict(self):
        bs.migrate(self.root, self.cfg, delay=0)
        bs.pull(self.root, self.cfg)
        there = self.issue("Feature 2")
        there["body"] = there["body"].replace("| P1 |", "| P0 |")
        there["updated_at"] = "later"
        path = self.b / "features-planned.md"
        path.write_text(path.read_text().replace("| P1 |", "| P3 |"))
        out = bs.push(self.root, self.cfg, delay=0)
        self.assertEqual(len(out["conflicts"]), 1)
        self.assertIn("| P0 |", self.issue("Feature 2")["body"])

    def test_an_outsiders_issue_is_not_read(self):
        bs.migrate(self.root, self.cfg, delay=0)
        self.issue("Feature 2")["author_association"] = "NONE"
        out = bs.pull(self.root, self.cfg, force=True)
        self.assertEqual(out["pulled"], 3)
        self.assertFalse((self.b / "features/002-two.md").exists())


if __name__ == "__main__":
    unittest.main()
