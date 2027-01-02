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

| # | Change name | Priority | Implementation | Summary | Brief |
| - | --- | --- | --- | --- | --- |
| 2 | `two` | P1 | ⬜ Pending | Uses a \\| pipe, see #7 and @someone. | [brief](features/002-two.md) |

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
            self.issues[n] = {"number": n, "state": "open", "author_association": "OWNER"}
            self.apply(n, payload)
        else:
            n = int(url.rsplit("/", 1)[1])
            self.apply(n, payload)
        self.issues[n]["updated_at"] = str(self.clock)
        return dict(self.issues[n])


    statuses = True                                  # False: a repository without issue statuses

    def apply(self, n, payload):
        payload = dict(payload)
        status = payload.pop("status", None)
        self.issues[n].update(payload)
        if status and self.statuses:
            category = "started" if status == "In progress" else "backlog"
            self.issues[n]["status"] = {"name": status, "category": category}


def said(items):
    """What the items say: a missing cell is an empty one."""
    return {k: (v["table"], v["file"], {c: x for c, x in v["row"].items() if x}, v["text"]) for k, v in items.items()}


def moved(items):
    """The items of the file backlog, as they are after the move: ids are the issue numbers."""
    for (kind, ident), item in items.items():
        item["row"]["Previous id"] = f"Feature {ident}" if kind == "feature" else ident
    remote = bs.marked("o/r")
    return bs.renumber(items, {key: remote[key]["number"] for key in items})


class WrappedLinkTest(unittest.TestCase):
    def test_own_links_put_in_code_are_read_as_links(self):
        url = "https://github.com/o/r/blob/develop/openspec/a.md#bk"
        self.assertEqual(bs.plain(f"[spec](`` {url} ``)"), f"[spec]({url})\n")
        refs = "[BUG-1](https://github.com/o/r/issues/1#bk-ref)/[BUG-2](https://github.com/o/r/issues/2#bk-ref)"
        self.assertEqual(bs.plain(f"as `` {refs} `` does"), f"as {refs} does\n")

    def test_other_code_is_left_alone(self):
        for text in ("`` a ` b ``", "`` https://example.com/x#bk ``"):
            self.assertEqual(bs.plain(text), text + "\n")


class SyncTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.b = self.root / "docs/backlog"
        (self.b / "features").mkdir(parents=True)
        (self.b / "bugs").mkdir()
        (self.root / ".backlog-kit.toml").write_text('[backlog]\nstorage = "github"\nrepo = "o/r"\n', encoding="utf-8")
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

    def view(self):
        """The backlog as the scripts read it with GitHub storage."""
        bk.forget_backlog()
        return bk.backlog_path(self.root)

    def read(self):
        """The items as the issues say them."""
        return bs.fetch(self.root, self.cfg)[0]

    def draft(self, target, old=None, new=None):
        path = self.root.parent / f"{self.root.name}-{target}.md"
        self.addCleanup(path.unlink, missing_ok=True)
        text = bs.show(self.root, self.cfg, [str(target)])
        if old:
            self.assertIn(old, text)
            text = text.replace(old, new)
        path.write_text(text, encoding="utf-8")
        return path

    def new_draft(self, kind, ident, cells, text):
        path = self.root.parent / f"{self.root.name}-{ident}.md"
        self.addCleanup(path.unlink, missing_ok=True)
        draft = bs.template(kind)
        draft = draft.replace("| # | new |" if kind == "feature" else "| Bug ID | BUG-new |",
                              f"| # | {ident} |" if kind == "feature" else f"| Bug ID | {ident} |")
        for column, value in cells.items():
            draft = draft.replace(f"| {column} |  |", f"| {column} | {value} |")
        path.write_text(draft.split("\n# ")[0] + "\n" + text, encoding="utf-8")
        return path

    def test_two_bugs_that_share_an_id_get_an_issue_each(self):
        path = self.b / "bugs-fixed.md"
        path.write_text(path.read_text(encoding="utf-8") + "| [BUG-001](bugs/BUG-001.md) | S4 | 2026-01-09 | Other. |\n", encoding="utf-8")
        shared = "# BUG-001 — It broke\n\nA.\n\n# BUG-001 — Another one\n\nB.\n"
        (self.b / "bugs/BUG-001.md").write_text(shared, encoding="utf-8")
        self.assertEqual(bs.migrate(self.root, self.cfg, delay=0)["created"], 5)
        self.assertIn("B.", self.issue("BUG-001~2")["body"])
        self.assertNotIn("A.", self.issue("BUG-001~2")["body"])
        before = bs.read_items(self.b)
        self.assertEqual(said(self.read()), said(moved(before)))
        files = [(self.view() / f"bugs/BUG-{self.issue(i)['number']}.md").read_text(encoding="utf-8") for i in ("BUG-001", "BUG-001~2")]
        self.assertEqual(files, [f"# BUG-{self.issue(i)['number']} — {t}\n" for i, t in
                                 (("BUG-001", "It broke\n\nA."), ("BUG-001~2", "Another one\n\nB."))])

    def test_migrate_then_reading_gives_the_same_items(self):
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
        self.assertEqual(said(self.read()), said(moved(before)))        # from the issues alone
        self.assertEqual(said(bs.read_items(self.view())), said(moved(before)))
        self.assertEqual([p.name for p in self.b.rglob("*.md")], [])       # nothing was written

    def test_what_the_files_say_outside_the_rows_moves_to_the_issues(self):
        planned = self.b / "features-planned.md"
        planned.write_text(planned.read_text(encoding="utf-8") + "\n## Dependencies\n\n### Hard implementation dependencies\n\n"
                           "**Feature 2 → Feature 1** (done)\n\nIt reuses the dialog.\n\n"
                           "### Recommended implementation order\n\n- `two` (#2) — small first.\n", encoding="utf-8")
        bugs = self.b / "bugs-open.md"
        bugs.write_text(bugs.read_text(encoding="utf-8") + "\n## Recommended fix order\n\n- BUG-002 — fix it with BUG-001\n", encoding="utf-8")
        self.assertEqual(bs.migrate(self.root, self.cfg, delay=0)["lines_left_in_git_only"], [])
        one, two = self.issue("Feature 1")["number"], self.issue("Feature 2")["number"]
        body = self.issue("Feature 2")["body"]
        self.assertIn(f"- Depends on: [Feature {one}](https://github.com/o/r/issues/{one}#bk-ref)", body)
        self.assertIn("## Order\n\nPosition: 1\n\nsmall first.", body)
        self.assertIn("It reuses the dialog.", body)
        self.assertIn(f"Related in the fix order to [BUG-{self.issue('BUG-002')['number']}](", self.issue("BUG-001")["body"])
        text = (self.view() / "features-planned.md").read_text(encoding="utf-8")
        self.assertIn(f"**Feature {two} → Feature {one}**", text)
        self.assertIn(f"- `two` (#{two}) — small first.", text)
        self.assertEqual(bk.hard_dependencies(text.split("\n")), [(str(two), str(one))])

    def test_a_dependency_typed_on_github_is_read(self):
        bs.migrate(self.root, self.cfg, delay=0)
        one, two = self.issue("Feature 1"), self.issue("Feature 2")
        two["body"] += f"\n## Dependencies\n\n- Depends on: #{one['number']}\n"
        two["updated_at"] = "edited"
        lines = (self.view() / "features-planned.md").read_text(encoding="utf-8").split("\n")
        self.assertEqual(bk.hard_dependencies(lines), [(str(two["number"]), str(one["number"]))])
        bs.edit(self.root, self.cfg, str(two["number"]), append="More.", delay=0)
        n = one["number"]
        self.assertRegex(self.issue("Feature 2")["body"], rf"- Depends on: (\[#{n}\]\(|#{n}\n)")   # still a link

    def test_a_backlog_that_starts_empty_needs_no_migration(self):
        for name in self.files:
            (self.b / name).unlink()
        self.assertEqual(self.read(), {})
        self.assertTrue((self.view() / "bugs-open.md").is_file())
        path = self.new_draft("bug", "BUG-new", {"Severity": "S2", "Summary": "Broke."}, "# BUG-new — Broke\n")
        self.assertEqual(bs.save(self.root, self.cfg, [path], delay=0)["created"], ["bug BUG-101"])

    def test_code_rewritten_on_the_way_in_is_read_as_it_was(self):
        stored = 'Show `` \u02cb&lt;img src="data:x"&gt;\u02cb `` here.\n'
        self.assertEqual(bs.plain(stored), 'Show `<img src="data:x">` here.\n')

    def test_the_issue_number_is_the_id_and_the_old_one_is_kept(self):
        bs.migrate(self.root, self.cfg, delay=0)
        for (kind, ident), item in self.read().items():
            self.assertIn(bs.number_of(ident), self.hub.issues)
            self.assertTrue(item["row"]["Previous id"].startswith("Feature " if kind == "feature" else "BUG-"))
        two = self.issue("Feature 2")
        self.assertIn("| Previous id | Feature 2 |", two["body"])
        self.assertEqual(two["title"], "two")
        self.assertIn("\n# <!--bk-id-->two\n", two["body"])            # no id in the title or the heading

    def test_no_old_id_is_left_in_the_text(self):
        brief = self.b / "features/001-one.md"
        brief.write_text("# Feature 1 — one\n\nAfter #2, 2 (`a-b`, done) and post-BUG-001; PR #2 stays.\n\n"
                         "```yaml\nx: 1   # feature #2\n```\n", encoding="utf-8")
        bs.migrate(self.root, self.cfg, delay=0)
        two, bug = self.issue("Feature 2")["number"], self.issue("BUG-001")["number"]
        text = (self.view() / f"features/{self.issue('Feature 1')['number']}-one.md").read_text(encoding="utf-8")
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
        path.write_text(path.read_text(encoding="utf-8").replace("(features/001-one.md) ·",
                                                 "(features/001-one.md) · [spec](../../openspec/p.md) ·"), encoding="utf-8")
        brief = self.b / "features/001-one.md"
        brief.write_text("# Feature 1 — one\n\nSee [two](002-x.md), [bug](../bugs/BUG-001.md) and "
                         "[two](features/002-two.md).\n", encoding="utf-8")
        before = bs.read_items(self.b)
        bs.migrate(self.root, self.cfg, delay=0)
        body = self.issue("Feature 1")["body"]
        one = self.issue("Feature 1")["number"]
        self.assertIn(f"brief<!--bk-link:features/{one}-one.md-->", body)
        self.assertIn("[spec](https://github.com/o/r/blob/develop/openspec/p.md#bk)", body)
        two = self.issue("Feature 2")["number"]
        self.assertIn(f"https://github.com/o/r/issues/{two}#bk:features/{two}-two.md", body)
        self.assertEqual(said(self.read()), said(moved(before)))

    def test_items_named_in_the_text_link_to_their_issues(self):
        brief = self.b / "features/001-one.md"
        text = "# Feature 1 — one\n\nBefore BUG-002, after feature 2 and `two` (#2); not `BUG-001`, not Feature 9.\n"
        brief.write_text(text, encoding="utf-8")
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
        self.assertEqual((self.view() / f"features/{one}-one.md").read_text(encoding="utf-8"),
                         f"# Feature {one} — one\n\nBefore BUG-{bug}, after feature {two} and `two` (#{two}); "
                         f"not `BUG-{old}`, not Feature 9.\n")

    def test_archiving_closes_the_issue_and_a_new_bug_gets_its_number(self):
        bs.migrate(self.root, self.cfg, delay=0)
        two = self.issue("Feature 2")["number"]
        out = bs.edit(self.root, self.cfg, str(two), table="implemented",
                      values=["Details=archived 2026-02-01"], delay=0)
        self.assertEqual((out["updated"], out["conflicts"]), ([f"feature {two}"], []))
        self.assertEqual(self.hub.issues[two]["state"], "closed")
        row = self.read()[("feature", str(two))]["row"]
        self.assertEqual((row["Priority"], row["Previous id"], "Summary" in row), ("P1", "Feature 2", False))
        path = self.new_draft("bug", "BUG-new", {"Severity": "S2", "Summary": "New."}, "# BUG-new — New\n")
        out = bs.save(self.root, self.cfg, [path], delay=0)
        self.assertEqual((out["created"], out["ids"]), (["bug BUG-105"], {"BUG-new": "BUG-105"}))
        self.assertEqual((self.hub.issues[105]["state"], self.hub.issues[105]["title"]), ("open", "New"))
        self.assertEqual((self.view() / "bugs/BUG-105.md").read_text(encoding="utf-8"), "# BUG-105 — New\n")
        self.assertFalse((self.view() / "bugs/BUG-new.md").exists())

    def test_new_items_that_name_each_other_get_their_numbers(self):
        for name in self.files:
            (self.b / name).unlink()
        paths = [self.new_draft("feature", "new", {"Change name": "`first`"}, "# Feature new — first\n"),
                 self.new_draft("feature", "new2", {"Change name": "`second`"},
                                "# Feature new2 — second\n\n## Dependencies\n\n- Depends on: Feature new\n")]
        self.assertEqual(bs.save(self.root, self.cfg, paths, delay=0)["ids"],
                         {"feature new": "101", "feature new2": "102"})
        self.assertIn("- Depends on: [Feature 101](", self.hub.issues[102]["body"])
        lines = (self.view() / "features-planned.md").read_text(encoding="utf-8").split("\n")
        self.assertEqual(bk.hard_dependencies(lines), [("102", "101")])
        self.assertEqual((self.view() / "features/102-second.md").read_text(encoding="utf-8").split("\n")[0], "# Feature 102 — second")

    def test_a_change_on_github_since_it_was_shown_is_a_conflict(self):
        bs.migrate(self.root, self.cfg, delay=0)
        there = self.issue("Feature 2")
        path = self.draft(there["number"], "| P1 |", "| P3 |")
        there["body"] = there["body"].replace("| P1 |", "| P0 |")
        there["updated_at"] = "later"
        out = bs.save(self.root, self.cfg, [path], delay=0)
        self.assertEqual(len(out["conflicts"]), 1)
        self.assertIn("| P0 |", self.issue("Feature 2")["body"])

    def test_an_outsiders_issue_is_not_read(self):
        bs.migrate(self.root, self.cfg, delay=0)
        self.issue("Feature 2")["author_association"] = "NONE"
        self.assertEqual(len(self.read()), 3)
        self.assertFalse((self.view() / f"features/{self.issue('Feature 2')['number']}-two.md").exists())

    def test_an_issue_stores_no_id_or_file_name_and_reading_gives_them(self):
        bs.migrate(self.root, self.cfg, delay=0)
        for issue in self.hub.issues.values():
            self.assertNotRegex(issue["body"], r"(?m)^\| (File|#|Bug ID) \|")
        items = self.read()
        two = str(self.issue("Feature 2")["number"])
        self.assertEqual((items[("feature", two)]["row"]["#"], items[("feature", two)]["file"]), (two, f"{two}-two.md"))
        bug = f"BUG-{self.issue('BUG-001')['number']}"
        self.assertEqual((items[("bug", bug)]["row"]["Bug ID"], items[("bug", bug)]["file"]),
                         (f"[{bug}](bugs/{bug}.md)", f"{bug}.md"))

    def test_a_new_item_that_names_no_other_is_written_once(self):
        bs.migrate(self.root, self.cfg, delay=0)
        path = self.new_draft("feature", "new", {"Change name": "`lone`", "Priority": "P2"}, "# Feature new — lone\n\nText.")
        before, writes = self.hub.clock, []
        real = bs.gh
        self.addCleanup(setattr, bs, "gh", real)
        bs.gh = lambda args, payload=None, tries=8: (writes.append(args[1]) if args[0] == "-X" else None,
                                                     real(args, payload))[1]
        number = int(bs.save(self.root, self.cfg, [path], delay=0)["ids"]["feature new"])
        self.assertEqual(writes, ["POST"])
        item = self.read()[("feature", str(number))]
        self.assertEqual((item["row"]["#"], item["file"]), (str(number), f"{number}-lone.md"))
        self.assertTrue(item["text"].startswith(f"# Feature {number} — lone"))

    def bug(self):
        """(number, id) of the migrated Won't fix bug."""
        bs.migrate(self.root, self.cfg, delay=0)
        number = self.issue("BUG-002")["number"]
        return number, f"BUG-{number}"

    def status(self, ident):
        return self.read()[("bug", ident)]["row"]["Status"]

    def test_the_status_of_an_open_bug_is_its_labels_and_issue_status(self):
        number, ident = self.bug()
        issue = self.hub.issues[number]
        self.assertNotIn("| Status |", issue["body"])
        self.assertIn("wontfix", issue["labels"])
        for value, labels, status in (("\u2753 Cannot reproduce", ["bug", "cannot reproduce"], None),
                                      ("\U0001F536 In Progress", ["bug"], "In progress"),
                                      ("\u2B1C Open", ["bug"], "Backlog")):
            bs.edit(self.root, self.cfg, ident, values=[f"Status={value}"], delay=0)
            issue = self.hub.issues[number]
            self.assertEqual((sorted(issue["labels"]), self.status(ident)), (labels, value))
            if status:
                self.assertEqual(issue["status"]["name"], status)
        self.assertEqual(issue["state"], "open")

    def test_without_issue_statuses_the_row_keeps_in_progress(self):
        number, ident = self.bug()
        self.hub.statuses = False
        bs.edit(self.root, self.cfg, ident, values=["Status=\U0001F536 In Progress"], delay=0)
        self.assertIn("| Status | \U0001F536 In Progress |", self.hub.issues[number]["body"])
        self.assertEqual(self.status(ident), "\U0001F536 In Progress")

    def test_the_implementation_of_a_planned_feature_is_its_issue_status(self):
        bs.migrate(self.root, self.cfg, delay=0)
        number = self.issue("Feature 2")["number"]
        value = lambda: self.read()[("feature", str(number))]["row"]["Implementation"]
        self.assertNotIn("| Implementation |", self.hub.issues[number]["body"])
        self.assertEqual(value(), "\u2B1C Pending")
        for written, status in (("\U0001F504 In progress", "In progress"), ("\u2B1C Pending", "Backlog"),
                                ("\U0001F536 In Progress", "In progress")):
            bs.edit(self.root, self.cfg, str(number), values=[f"Implementation={written}"], delay=0)
            self.assertEqual(self.hub.issues[number]["status"]["name"], status)
        self.assertEqual(value(), "\U0001F536 In Progress")

    def test_a_status_the_issue_cannot_say_keeps_its_row(self):
        bs.migrate(self.root, self.cfg, delay=0)
        number = self.issue("Feature 2")["number"]
        bs.edit(self.root, self.cfg, str(number), values=["Implementation=\u2705 Implemented"], delay=0)
        self.assertIn("| Implementation | \u2705 Implemented |", self.hub.issues[number]["body"])

    def test_open_or_closed_says_the_table_and_the_title_says_the_change_name(self):
        bs.migrate(self.root, self.cfg, delay=0)
        number = self.issue("Feature 2")["number"]
        issue = self.hub.issues[number]
        self.assertNotRegex(issue["body"], r"(?m)^\| (Table|Change name) \|")
        item = lambda: self.read()[("feature", str(number))]
        self.assertEqual((item()["table"], item()["row"]["Change name"]), ("planned", "`two`"))
        issue.update(title="renamed", state="closed", state_reason="completed")     # done by hand on GitHub
        self.assertEqual((item()["table"], item()["row"]["Change name"], item()["file"]),
                         ("implemented", "`renamed`", f"{number}-renamed.md"))
        issue.update(state_reason="not_planned")
        self.assertEqual(item()["table"], "planned")

    def test_the_view_reads_issues_and_never_the_files_on_disk(self):
        bs.migrate(self.root, self.cfg, delay=0)
        two = self.issue("Feature 2")["number"]
        (self.b / "features-planned.md").write_text("stale", encoding="utf-8")
        (self.b / "definition-of-done.md").write_text("done\n", encoding="utf-8")
        view = self.view()
        self.assertIn("`two`", (view / "features-planned.md").read_text(encoding="utf-8"))
        self.assertEqual([p.name for p in (view / "features").glob("*.md")],
                         sorted([f"{two}-two.md", f"{self.issue('Feature 1')['number']}-one.md"]))
        self.assertEqual((view / "definition-of-done.md").read_text(encoding="utf-8"), "done\n")
        with self.assertRaises(TypeError):
            open(view / "features-planned.md")

    def test_with_markdown_storage_the_files_are_the_backlog(self):
        (self.root / ".backlog-kit.toml").write_text('[backlog]\nstorage = "files"\n', encoding="utf-8")
        folder = self.view()
        self.assertEqual(folder, self.b)
        self.assertEqual((folder / "features-planned.md").read_text(encoding="utf-8"), PLANNED)
        self.assertEqual(self.hub.clock, 0)                              # GitHub was never asked


if __name__ == "__main__":
    unittest.main()
