#!/usr/bin/env python3
"""Tests for validate_task.py. Every git scenario runs in a throwaway repository."""
import contextlib
import io
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_DIR))

import dev.validate_task as vt
from lib.common import render_task_card, set_card_status

TEMPLATES = SCRIPTS_DIR.parent / "wiki-templates"
OPEN = "tasks/2026-12-23-foo.md"
DONE = "tasks/done/2026-12/2026-12-23-foo.md"
RESOLUTION = "\n## Resolution [2026-12-23]\n**Closed by**: go-specialist\n**Review**: red-team, no findings\n"
RESOLUTION += "**Architecture**: not affected: only tests\n"


def card(status="Queued", **overrides):
    values = dict(tag="BUG", title="Foo", date="2026-12-23", agent="debugger", priority="High",
                  source="code-review", problem="It breaks.", acceptance_criteria="- [ ] It works",
                  context="None.", status=status)
    values.update(overrides)
    return render_task_card(**values)


def messages(path, text):
    return [p.message for p in vt.check_card(path, text)]


class TestCheckCard(unittest.TestCase):
    def assertProblem(self, fragment, path, text):
        found = messages(path, text)
        self.assertTrue(any(fragment in m for m in found), f"{fragment!r} not in {found}")

    def test_rendered_template_is_valid(self):
        self.assertEqual(messages(OPEN, card()), [])

    def test_template_guidance_lists_exactly_the_accepted_statuses(self):
        text = (TEMPLATES / "TASK_CARD.md").read_text(encoding="utf-8")
        block = text.split("  status  ")[1].split("\nChecked by")[0]
        listed = re.findall(r"^ {26}(\S+(?: \S+)?) {2,}\S", block, flags=re.MULTILINE)
        self.assertEqual(tuple(listed), vt.STATUSES)

    def test_bmad_templates_only_need_a_status(self):
        for name in ("STORY.md", "EPIC.md"):
            text = (TEMPLATES / name).read_text(encoding="utf-8")
            self.assertEqual(messages(OPEN, text), [], name)
            self.assertProblem("no `**Status**:`", OPEN, text.replace("**Status**: Queued\n", ""))

    def test_missing_and_unknown_status(self):
        self.assertProblem("no `**Status**:`", OPEN, card().replace("**Status**: Queued\n", ""))
        self.assertProblem("unknown status", OPEN, card("Almost ready"))
        self.assertProblem("unknown status", OPEN, card("Queuedish"))

    def test_status_may_carry_a_note_and_any_case(self):
        for status in ("Blocked: waits for #12", "in progress", "**Needs Decision** (option B?)"):
            self.assertEqual(messages(OPEN, card(status)), [], status)

    def test_several_fields_on_one_line(self):
        text = ("# [FEAT][DB] Foo\n\n**Date**: 2026-12-23 | **Priority**: P2 (a | b) | **Status**: Blocked: waits for #1 "
                "| **Agent**: x | **Found by**: review\n\n## \u041a\u043e\u043d\u0442\u0435\u043a\u0441\u0442\nx\n\n## AC\n- [ ] y\n")
        self.assertEqual(messages(OPEN, text), [])
        self.assertEqual(vt.parse_card(text).header["Priority"], "P2 (a | b)")
        self.assertProblem("unknown status", OPEN, text.replace("Blocked:", "TODO"))

    def test_setting_the_status_replaces_every_style_and_keeps_the_neighbours(self):
        for before, after in (
            ("**Status**: TODO | \U0001f4c8 **Priority**: P2 | **Date**: d", "**Status**: Done | \U0001f4c8 **Priority**: P2 | **Date**: d"),
            ("\U0001f535 **Status**: Queued", "\U0001f535 **Status**: Done"),
            ("| **Status**: Queued", "| **Status**: Done"),
            ("**Status: Queued** | **Date**: d", "**Status**: Done | **Date**: d"),
        ):
            self.assertEqual(set_card_status(before + "\n\n", "Done"), after + "\n\n")

    def test_emoji_before_the_priority_value(self):
        def bad(value):
            return any(p.key == "header-Priority" for p in vt.check_card(OPEN, card(priority=value)))
        self.assertFalse(bad("\U0001f7e1 Medium (a note)"))
        self.assertTrue(bad("\U0001f7e1 Someday"))

    def test_emoji_header_line(self):
        text = "# [PERF] Foo\n\n🤖 **Flow: [L2]** | 📈 **Priority: P3** | 🧠 **Domain: a, b**\n**Status**: Queued\n"
        header = vt.parse_card(text).header
        self.assertEqual((header["Flow"], header["Priority"], header["Domain"]), ("[L2]", "P3", "a, b"))
        self.assertProblem("priority must start", OPEN, text.replace("P3", "P9"))

    def test_bold_prose_and_lists_are_not_fields(self):
        header = vt.parse_card("# [BUG] Foo\n\n- **Status**: Queued\n> **Status**: Queued\n**Note** text: x\n").header
        self.assertEqual(header, {})

    def test_status_below_the_header_does_not_count(self):
        text = card().replace("**Status**: Queued\n", "") + "\n## Log\n**Status**: Queued\n"
        self.assertProblem("no `**Status**:`", OPEN, text)

    def test_status_must_match_the_folder(self):
        self.assertProblem("not in tasks/done/", OPEN, card("Done"))
        self.assertProblem("tasks/deferred/", "tasks/deferred/2026-12-23-foo.md", card())
        self.assertEqual(messages("tasks/deferred/2026-12-23-foo.md", card("Deferred")), [])
        self.assertProblem("not 'Done'", DONE, card("In Review") + RESOLUTION)

    def test_header_sections_and_name(self):
        self.assertProblem("`**Agent**:`", OPEN, card(agent="x").replace("**Agent**: `x`\n", ""))
        self.assertProblem("priority must", OPEN, card(priority="Someday"))
        self.assertProblem("no filled `## Problem`", OPEN, card(problem=""))
        self.assertProblem("no `- [ ]` items", OPEN, card(acceptance_criteria="It works"))
        self.assertProblem("file name", "tasks/foo.md", card())
        self.assertProblem("no title", OPEN, card().replace("# [BUG] ", "# "))

    def test_russian_headings_are_accepted(self):
        for heading in vt.SECTIONS["Problem"]:
            text = card().replace("## Problem", f"## {heading.capitalize()} (main)")
            self.assertEqual(messages(OPEN, text), [], heading)

    def test_fenced_code_is_not_structure(self):
        text = card(problem="```\n## Resolution\n**Status**: Done\n```\nstill the problem")
        self.assertEqual(messages(OPEN, text), [])

    def test_closed_card_needs_resolution_and_review(self):
        self.assertEqual(messages(DONE, card("Done") + RESOLUTION), [])
        self.assertProblem("without a filled `## Resolution", DONE, card("Done"))
        for review in ("", "pending", "none", "N/A", "<who reviewed>", "TBD", "no", "-", "**pending**", "`TBD`",
                       "not performed", "not reviewed yet", "waiting for reviewer", "WIP", "\u2014", "?",
                       "\u043d\u0435\u0442", "\u043d\u0435 \u043f\u0440\u043e\u0432\u043e\u0434\u0438\u043b\u043e\u0441\u044c"):
            text = card("Done") + RESOLUTION.replace("red-team, no findings", review)
            self.assertProblem("without an independent review", DONE, text)

    def test_honest_review_lines_are_accepted(self):
        line = "**Review**: red-team, no findings"
        for review in ("**Review**: No blocking findings; reviewed by red-team", "**Review:** none found by red-team",
                       "- **Review**: red-team, fixed two issues", "**Review** (2 rounds): red-team",
                       "**Review**:\n\n- red-team, no findings",
                       "**Review**: \u043d\u0435\u0442 \u0437\u0430\u043c\u0435\u0447\u0430\u043d\u0438\u0439, red-team"):
            self.assertEqual(messages(DONE, card("Done") + RESOLUTION.replace(line, review)), [], review)

    def test_review_in_code_or_comment_does_not_count(self):
        line = "**Review**: red-team, no findings"
        for hidden in (f"```\n{line}\n```", f"<!-- {line} -->", "**Review**:\n**Closed by**: x"):
            self.assertProblem("without an independent review", DONE, card("Done") + RESOLUTION.replace(line, hidden))

    def test_closed_card_says_what_happened_to_the_architecture_file(self):
        line = "**Architecture**: not affected: only tests"
        for good in ("**Architecture**: docs/architecture.md: new row", "**Architecture:** `docs/architecture.md`, new row",
                     "**Architecture**: `not affected: only tests`",
                     "- **Architecture**: \u043d\u0435 \u0437\u0430\u0442\u0440\u043e\u043d\u0443\u0442\u0430: \u0442\u043e\u043b\u044c\u043a\u043e \u0442\u0435\u0441\u0442\u044b"):
            self.assertEqual(messages(DONE, card("Done") + RESOLUTION.replace(line, good)), [], good)
        for bad in ("", "**Architecture**:", "**Architecture**: not affected", "**Architecture**: yes",
                    "**Architecture**: docs/architecture.md", "**Architecture**: not affected: <why>",
                    "**Architecture**: not affected: TODO", "**Architecture**: _not affected: n/a_",
                    "**Architecture**: docs/architecture.md: n/a",
                    "**Architecture**: <architecture file.md>: <what changed>", "**Architecture**:\n**Closed by**: a.md x"):
            self.assertProblem("without the architecture line", DONE, card("Done") + RESOLUTION.replace(line, bad))

    def test_template_placeholders_are_not_values(self):
        self.assertProblem("unknown status", OPEN, card("Queued / In Progress / Done"))
        self.assertProblem("no `**Status**:`", OPEN, card().replace("**Status**: Queued", "<!-- **Status**: Queued -->"))
        self.assertProblem("must be YYYY-MM-DD", OPEN, card(date="YYYY-MM-DD"))

    def test_quoted_comment_opener_does_not_swallow_the_card(self):
        self.assertEqual(messages(OPEN, card(problem="The `<!--` marker is lost.", context="And `-->` too.")), [])

    def test_title_variants(self):
        for title in ("# [E2E] ", "# [SECURITY/UX] ", "# [BUG][UX] "):
            self.assertEqual(messages(OPEN, "\ufeff" + card().replace("# [BUG] ", title)), [], title)

    def test_attachments_are_not_cards(self):
        self.assertTrue(vt.is_card(OPEN) and vt.is_card(DONE) and vt.is_card("tasks/deferred/a.md"))
        for path in ("tasks/2026-12-23-foo/notes.md", "tasks/README.md", "tasks/done/INDEX.md", "wiki/a.md"):
            self.assertFalse(vt.is_card(path), path)

    def test_unchecked_items_of_a_closed_card_are_a_note(self):
        self.assertEqual(vt.notes(DONE, card("Done") + RESOLUTION), ["closed with 1 unchecked acceptance item(s)"])
        self.assertEqual(vt.notes(OPEN, card()), [])


class TestSetCardStatus(unittest.TestCase):
    def test_replaces_only_the_header_value(self):
        text = card() + "\n## Log\n**Status**: Queued\n"
        result = set_card_status(text, "Done")
        self.assertIn("**Status**: Done", result.split("## ")[0])
        self.assertTrue(result.endswith("## Log\n**Status**: Queued\n"))

    def test_replaces_a_value_that_shares_its_line(self):
        text = "# [BUG] Foo\n\n**Date**: 2026-12-23 | **Status**: TODO, later | **Epic**: x\n\n## Problem\n"
        self.assertEqual(set_card_status(text, "Done"), text.replace("TODO, later", "Done"))
        text = text.replace(" | **Epic**: x", "")
        self.assertEqual(set_card_status(text, "Done"), text.replace("TODO, later", "Done"))

    def test_inserts_when_missing(self):
        self.assertEqual(set_card_status("# [BUG] A\n\n**Date**: d\nmore\n\n## P\nx\n", "Done"),
                         "# [BUG] A\n\n**Status**: Done\n**Date**: d\nmore\n\n## P\nx\n")
        self.assertEqual(set_card_status("# [BUG] A\n\n## P\n", "Done"),
                         "# [BUG] A\n\n**Status**: Done\n\n## P\n")


class TestChanged(unittest.TestCase):
    LEGACY = "# [BUG] Old\n\n**Date**: 2026-08-01\n\n## Notes\n" + "Some text of the old card.\n" * 20

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "tests@example.com")
        self.git("config", "user.name", "tests")
        self.git("config", "commit.gpgsign", "false")
        self.write("tasks/2026-08-01-old.md", self.LEGACY)
        self.write("tasks/done/2026-08/2026-08-02-closed.md", self.LEGACY.replace("Old", "Closed"))
        self.write("tasks/done/INDEX.md", "index\n")
        self.commit()
        self.git("checkout", "-q", "-b", "work")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def write(self, path, text):
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_text(text, encoding="utf-8")

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")

    def check(self):
        self.commit()
        count, errors, warnings = vt.check_changed("main", self.root)
        return count, [m for _, m in errors], [m for _, m in warnings]

    def test_untouched_cards_and_index_are_ignored(self):
        self.write("tasks/done/INDEX.md", "new index\n")
        self.write("server/main.go", "package main\n")
        self.assertEqual(self.check(), (0, [], []))

    def test_new_card_is_checked_in_full(self):
        self.write(OPEN, card().replace("**Status**: Queued\n", ""))
        count, errors, _ = self.check()
        self.assertEqual((count, len(errors)), (1, 1))

    def test_editing_an_old_card_only_warns_about_old_problems(self):
        self.write("tasks/2026-08-01-old.md", self.LEGACY + "one more line\n")
        count, errors, warnings = self.check()
        self.assertEqual((count, errors), (1, []))
        self.assertTrue(warnings)

    def test_editing_an_old_card_cannot_add_a_problem(self):
        self.write("tasks/2026-08-01-old.md", self.LEGACY.replace("**Date**", "**Status**: Whatever\n**Date**"))
        _, errors, _ = self.check()
        self.assertEqual(len(errors), 1)
        self.assertIn("unknown status", errors[0])

    def test_closing_an_old_card_enforces_the_closing_rules_only(self):
        self.write("tasks/done/2026-08-01-old.md", self.LEGACY)
        (self.root / "tasks/2026-08-01-old.md").unlink()
        _, errors, warnings = self.check()
        self.assertEqual(len(errors), 2, errors)  # status, resolution
        self.assertTrue(any("`**Agent**:`" in w for w in warnings))

    def test_properly_closed_old_card_passes(self):
        (self.root / "tasks/2026-08-01-old.md").unlink()
        self.write("tasks/done/2026-08/2026-08-01-old.md", set_card_status(self.LEGACY, "Done") + RESOLUTION
                   + "Evidence that makes git see a new file.\n" * 200)
        self.assertEqual(self.check()[1], [])

    def test_moving_an_already_closed_card_only_warns(self):
        (self.root / "tasks/done/2026-08/2026-08-02-closed.md").unlink()
        self.write("tasks/done/2026-08-02-closed.md", self.LEGACY.replace("Old", "Closed"))
        self.assertEqual(self.check()[1], [])

    def test_deleted_card_is_a_warning(self):
        (self.root / "tasks/2026-08-01-old.md").unlink()
        count, errors, warnings = self.check()
        self.assertEqual((count, errors, len(warnings)), (0, [], 1))

    def test_new_name_does_not_inherit_old_excuses(self):
        (self.root / "tasks/2026-08-01-old.md").unlink()
        self.write("tasks/2026-12-23-new.md", self.LEGACY)
        self.assertTrue(self.check()[1])

    def test_a_card_from_another_folder_keeps_its_old_excuses(self):
        self.git("checkout", "-q", "main")
        self.write("tasks/icebox/2026-08-03-cold.md", self.LEGACY)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")
        self.git("checkout", "-q", "-B", "work")
        (self.root / "tasks/icebox/2026-08-03-cold.md").unlink()
        self.write("tasks/deferred/2026-08-03-cold.md", set_card_status(self.LEGACY, "Deferred"))
        count, errors, warnings = self.check()
        self.assertEqual((count, errors), (1, []))
        self.assertTrue(warnings)

    def test_changing_folder_requires_a_status(self):
        (self.root / "tasks/2026-08-01-old.md").unlink()
        self.write("tasks/deferred/2026-08-01-old.md", self.LEGACY)
        _, errors, _ = self.check()
        self.assertEqual(len(errors), 1)
        self.assertIn("no `**Status**:`", errors[0])

    def test_partial_improvement_of_an_old_card_passes(self):
        self.write("tasks/2026-08-01-old.md", self.LEGACY + "\n## Acceptance Criteria\nstill prose\n")
        self.assertEqual(self.check()[1], [])

    def test_non_ascii_file_name(self):
        self.write("tasks/2026-12-23-\u0444\u0443.md", card())
        self.assertEqual(self.check(), (1, [], []))


class TestMain(unittest.TestCase):
    def run_main(self, *argv, env=None):
        out, err = io.StringIO(), io.StringIO()
        with patch.dict(os.environ, env or {"GITHUB_ACTIONS": ""}), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = vt.main(list(argv))
        return code, out.getvalue() + err.getvalue()

    def test_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tasks" / "2026-12-23-foo.md"
            path.parent.mkdir()
            path.write_text(card(), encoding="utf-8")
            self.assertEqual(self.run_main(str(path))[0], 0)
            path.write_text(card("Nope"), encoding="utf-8")
            code, out = self.run_main(str(path), env={"GITHUB_ACTIONS": "true"})
            self.assertEqual(code, 1)
            self.assertIn("::error file=", out)
        self.assertEqual(self.run_main("--changed", "no-such-ref-at-all")[0], 2)

    def test_annotation_is_escaped(self):
        self.assertEqual(vt.escape("a%b\nc"), "a%25b%0Ac")


if __name__ == "__main__":
    unittest.main()
