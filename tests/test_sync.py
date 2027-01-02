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
            n = len(self.issues) + 101
            self.issues[n] = {"number": n, "state": "open", "author_association": "OWNER", **payload}
        else:
            n = int(url.rsplit("/", 1)[1])
            self.issues[n].update(payload)
        self.issues[n]["updated_at"] = str(self.clock)
        return dict(self.issues[n])


def said(items):
    """What the items say: a missing cell is an empty one."""
    return {k: bs.digest(v) for k, v in items.items()}


def moved(items):
    """The items of the file backlog, as they are after the move: ids are the issue numbers."""
    for (kind, ident), item in items.items():
        item["row"]["Previous id"] = f"Feature {ident}" if kind == "feature" else ident
    remote = bs.marked("o/r")
    return bs.renumber(items, {key: remote[key]["number"] for key in items})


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

    def issue(self, old):
        """The issue of the item that had this id in the files (`Feature 2`, `BUG-001`)."""
        marker = f"feature {old[8:]} " if old.startswith("Feature ") else f"bug {old} "
        return next(i for i in self.hub.issues.values()
                    if i["body"].startswith(f"<!-- backlog-kit:item {marker}"))

    def test_two_bugs_that_share_an_id_get_an_issue_each(self):
        path = self.b / "bugs-fixed.md"
        path.write_text(path.read_text() + "| [BUG-001](bugs/BUG-001.md) | S4 | 2026-01-09 | Other. |\n")
        shared = "# BUG-001 — It broke\n\nA.\n\n# BUG-001 — Another one\n\nB.\n"
        (self.b / "bugs/BUG-001.md").write_text(shared)
        self.assertEqual(bs.migrate(self.root, self.cfg, delay=0)["created"], 5)
        self.assertIn("B.", self.issue("BUG-001~2")["body"])
        self.assertNotIn("A.", self.issue("BUG-001~2")["body"])
        before = bs.read_items(self.b)
        bs.pull(self.root, self.cfg, force=True)
        self.assertEqual(said(bs.read_items(self.b)), said(moved(before)))
        files = [(self.b / f"bugs/BUG-{self.issue(i)['number']}.md").read_text() for i in ("BUG-001", "BUG-001~2")]
        self.assertEqual(files, [f"# BUG-{self.issue(i)['number']} — {t}\n" for i, t in
                                 (("BUG-001", "It broke\n\nA."), ("BUG-001~2", "Another one\n\nB."))])

    def test_migrate_then_pull_gives_the_same_items(self):
        out = bs.migrate(self.root, self.cfg, delay=0)
        self.assertEqual(out["created"], 4)
        self.assertEqual({i["labels"][0] for i in self.hub.issues.values()}, {"feature", "bug"})
        self.assertEqual(self.issue("Feature 2")["state"], "open")
        self.assertEqual(self.issue("Feature 1")["state_reason"], "completed")
        self.assertEqual(self.issue("BUG-001")["state"], "closed")
        self.assertEqual(self.issue("BUG-002")["state_reason"], "not_planned")
        before = bs.read_items(self.b)
        for name in self.files:
            (self.b / name).unlink()
        bs.pull(self.root, self.cfg, force=True)              # from the issues alone
        self.assertEqual(said(bs.read_items(self.b)), said(moved(before)))

    def test_what_the_files_say_outside_the_rows_moves_to_the_issues(self):
        planned = self.b / "features-planned.md"
        planned.write_text(planned.read_text() + "\n## Dependencies\n\n### Hard implementation dependencies\n\n"
                           "**Feature 2 → Feature 1** (done)\n\nIt reuses the dialog.\n\n"
                           "### Recommended implementation order\n\n- `two` (#2) — small first.\n")
        bugs = self.b / "bugs-open.md"
        bugs.write_text(bugs.read_text() + "\n## Recommended fix order\n\n- BUG-002 — fix it with BUG-001\n")
        self.assertEqual(bs.migrate(self.root, self.cfg, delay=0)["lines_left_in_git_only"], [])
        one, two = self.issue("Feature 1")["number"], self.issue("Feature 2")["number"]
        body = self.issue("Feature 2")["body"]
        self.assertIn(f"- Depends on: [Feature {one}](https://github.com/o/r/issues/{one}#bk-ref)", body)
        self.assertIn("## Order\n\nPosition: 1\n\nsmall first.", body)
        self.assertIn("It reuses the dialog.", body)
        self.assertIn(f"Related in the fix order to [BUG-{self.issue('BUG-002')['number']}](", self.issue("BUG-001")["body"])
        for name in self.files:
            (self.b / name).unlink()
        bs.pull(self.root, self.cfg, force=True)
        text = planned.read_text()
        self.assertIn(f"**Feature {two} → Feature {one}**", text)
        self.assertIn(f"- `two` (#{two}) — small first.", text)
        self.assertEqual(bk.hard_dependencies(text.split("\n")), [(str(two), str(one))])

    def test_a_dependency_typed_on_github_is_read(self):
        bs.migrate(self.root, self.cfg, delay=0)
        one, two = self.issue("Feature 1"), self.issue("Feature 2")
        two["body"] += f"\n## Dependencies\n\n- Depends on: #{one['number']}\n"
        two["updated_at"] = "edited"
        bs.pull(self.root, self.cfg, force=True)
        lines = (self.b / "features-planned.md").read_text().split("\n")
        self.assertEqual(bk.hard_dependencies(lines), [(str(two["number"]), str(one["number"]))])
        bs.push(self.root, self.cfg, delay=0)
        path = self.b / f"features/{two['number']}-two.md"
        path.write_text(path.read_text() + "\nMore.\n")
        bs.push(self.root, self.cfg, delay=0)
        n = one["number"]
        self.assertRegex(self.issue("Feature 2")["body"], rf"- Depends on: (\[#{n}\]\(|#{n}\n)")   # still a link

    def test_a_backlog_that_starts_empty_needs_no_migration(self):
        for name in self.files:
            (self.b / name).unlink()
        self.assertEqual(bs.pull(self.root, self.cfg)["pulled"], 0)
        bugs = self.b / "bugs-open.md"
        bugs.write_text(bugs.read_text().replace("| --- | --- | --- | --- | --- | --- | --- |",
                        "| --- | --- | --- | --- | --- | --- | --- |\n| BUG-new | S2 | x | local | ⬜ Open | | Broke. |"))
        self.assertEqual(bs.push(self.root, self.cfg, delay=0)["created"], ["bug BUG-101"])

    def test_code_rewritten_on_the_way_in_is_read_as_it_was(self):
        stored = 'Show `` \u02cb&lt;img src="data:x"&gt;\u02cb `` here.\n'
        self.assertEqual(bs.plain(stored), 'Show `<img src="data:x">` here.\n')

    def test_the_issue_number_is_the_id_and_the_old_one_is_kept(self):
        bs.migrate(self.root, self.cfg, delay=0)
        for name in self.files:
            (self.b / name).unlink()
        bs.pull(self.root, self.cfg, force=True)
        items = bs.read_items(self.b)
        for (kind, ident), item in items.items():
            number = bs.number_of(ident)
            self.assertIn(number, self.hub.issues)
            self.assertTrue(item["row"]["Previous id"].startswith("Feature " if kind == "feature" else "BUG-"))
        two = self.issue("Feature 2")
        self.assertIn("| Previous id | Feature 2 |", two["body"])
        self.assertEqual(two["title"], "two")
        self.assertIn("\n# <!--bk-id-->two\n", two["body"])            # no id in the title or the heading

    def test_no_old_id_is_left_in_the_text(self):
        brief = self.b / "features/001-one.md"
        brief.write_text("# Feature 1 — one\n\nAfter #2, 2 (`a-b`, done) and post-BUG-001; PR #2 stays.\n\n"
                         "```yaml\nx: 1   # feature #2\n```\n")
        bs.migrate(self.root, self.cfg, delay=0)
        two, bug = self.issue("Feature 2")["number"], self.issue("BUG-001")["number"]
        bs.pull(self.root, self.cfg, force=True)
        text = (self.b / f"features/{self.issue('Feature 1')['number']}-one.md").read_text()
        self.assertIn(f"After #{two}, {two} (`a-b`, done) and post-BUG-{bug}; PR #2 stays.", text)
        self.assertIn(f"# feature #{two}\n", text)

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
        before = bs.read_items(self.b)
        bs.migrate(self.root, self.cfg, delay=0)
        body = self.issue("Feature 1")["body"]
        one = self.issue("Feature 1")["number"]
        self.assertIn(f"brief<!--bk-link:features/{one}-one.md-->", body)
        self.assertIn("[spec](https://github.com/o/r/blob/develop/openspec/p.md#bk)", body)
        two = self.issue("Feature 2")["number"]
        self.assertIn(f"https://github.com/o/r/issues/{two}#bk:features/{two}-two.md", body)
        bs.pull(self.root, self.cfg, force=True)
        self.assertEqual(said(bs.read_items(self.b)), said(moved(before)))

    def test_items_named_in_the_text_link_to_their_issues(self):
        brief = self.b / "features/001-one.md"
        text = "# Feature 1 — one\n\nBefore BUG-002, after feature 2 and `two` (#2); not `BUG-001`, not Feature 9.\n"
        brief.write_text(text)
        bs.migrate(self.root, self.cfg, delay=0)
        body = self.issue("Feature 1")["body"]
        url = "https://github.com/o/r/issues/"
        bug, two = self.issue("BUG-002")["number"], self.issue("Feature 2")["number"]
        one = self.issue("Feature 1")["number"]
        self.assertIn(f"[BUG-{bug}]({url}{bug}#bk-ref)", body)            # made after this one: the second pass
        self.assertIn(f"[feature {two}]({url}{two}#bk-ref)", body)
        self.assertIn(f"`two` ([#<!--bk-->{two}]({url}{two}#bk-ref))", body)
        old = self.issue("BUG-001")["number"]
        self.assertIn(f"`BUG-{old}`, not Feature 9", body)             # renamed, but no link inside code
        self.assertIn("# <!--bk-id-->one\n", body)                        # never itself
        self.assertEqual(bs.migrate(self.root, self.cfg, delay=0)["unchanged"], 4)
        bs.pull(self.root, self.cfg, force=True)
        self.assertEqual((self.b / f"features/{one}-one.md").read_text(),
                         f"# Feature {one} — one\n\nBefore BUG-{bug}, after feature {two} and `two` (#{two}); "
                         f"not `BUG-{old}`, not Feature 9.\n")

    def test_push_closes_an_archived_feature_and_creates_a_new_bug(self):
        bs.migrate(self.root, self.cfg, delay=0)
        bs.pull(self.root, self.cfg, force=True)
        two = self.issue("Feature 2")["number"]
        planned, done = self.b / "features-planned.md", self.b / "features-implemented.md"
        planned.write_text("\n".join(ln for ln in planned.read_text().split("\n") if "`two`" not in ln))
        done.write_text(done.read_text()
                        + f"| {two} | `two` | P1 | [brief](features/{two}-two.md) · archived 2026-02-01 |\n")
        bugs = self.b / "bugs-open.md"
        lines = bugs.read_text().split("\n")
        at = next(n for n, ln in enumerate(lines) if ln.startswith("| ---")) + 1
        lines.insert(at, "| [BUG-new](bugs/BUG-new.md) | S2 | | | ⬜ Open | | New. |")
        bugs.write_text("\n".join(lines))
        (self.b / "bugs/BUG-new.md").write_text("# BUG-new — New\n")
        with self.assertRaises(bs.SyncError):
            bs.pull(self.root, self.cfg)                    # would lose the changes
        out = bs.push(self.root, self.cfg, delay=0)
        self.assertEqual((out["created"], out["updated"], out["conflicts"]), (["bug BUG-105"], [f"feature {two}"], []))
        self.assertEqual(out["ids"], {"BUG-new": "BUG-105"})
        self.assertEqual(self.hub.issues[two]["state"], "closed")
        self.assertEqual((self.hub.issues[105]["state"], self.hub.issues[105]["title"]), ("open", "New"))
        self.assertEqual((self.b / "bugs/BUG-105.md").read_text(), "# BUG-105 — New\n")
        self.assertFalse((self.b / "bugs/BUG-new.md").exists())
        self.assertEqual(bs.push(self.root, self.cfg, delay=0)["updated"], [])

    def test_new_items_that_name_each_other_get_their_numbers(self):
        for name in self.files:
            (self.b / name).unlink()
        bs.pull(self.root, self.cfg)
        planned = self.b / "features-planned.md"
        lines = planned.read_text().split("\n")
        at = next(n for n, ln in enumerate(lines) if ln.startswith("| ---")) + 1
        lines[at:at] = ["| new | `first` |", "| new2 | `second` |"]
        planned.write_text("\n".join(lines))
        (self.b / "features/new-first.md").write_text("# Feature new — first\n")
        (self.b / "features/new2-second.md").write_text(
            "# Feature new2 — second\n\n## Dependencies\n\n- Depends on: Feature new\n")
        self.assertEqual(bs.push(self.root, self.cfg, delay=0)["ids"], {"feature new": "101", "feature new2": "102"})
        self.assertIn("- Depends on: [Feature 101](", self.hub.issues[102]["body"])
        bs.pull(self.root, self.cfg)
        self.assertEqual(bk.hard_dependencies(planned.read_text().split("\n")), [("102", "101")])
        self.assertEqual((self.b / "features/102-second.md").read_text().split("\n")[0], "# Feature 102 — second")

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
        self.assertFalse((self.b / f"features/{self.issue('Feature 2')['number']}-two.md").exists())


if __name__ == "__main__":
    unittest.main()
