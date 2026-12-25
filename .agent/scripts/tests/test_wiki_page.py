#!/usr/bin/env python3
"""Pages written by the scheduled reports and the ADR scripts must pass the wiki check."""
import argparse
import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

import analysis.quality_tracker as quality_tracker
import knowledge.adr_drafter as adr_drafter
import knowledge.adr_generator as adr_generator
import knowledge.adr_observer as adr_observer
import knowledge.auto_adr_drafter as auto_adr_drafter
import knowledge.generate_adr as generate_adr
import knowledge.wiki_report as wiki_report
import orchestration.blameless_retro as blameless_retro
from knowledge.obsidian_validator import Validator
from lib.paths import REPO_ROOT
from lib.wiki_page import front_matter, link_in_index

SKILL_SCRIPT = REPO_ROOT / ".agent/skills/architecture/scripts/generate_adr.py"
INDEX = front_matter("Index", ["project"], "active") + "# Index\n\n- [[first]]\n\n## Related\n\n- See [[_index|Home]]\n"


class TestWikiPage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        self.root = Path(tmp.name).resolve()
        self.vault = self.root / "wiki"
        for name in ("archive", "decisions"):
            (self.vault / name).mkdir(parents=True)
            (self.vault / name / "_index.md").write_text(INDEX, encoding="utf-8")
        (self.vault / "first.md").write_text(front_matter("First", ["project"], "active"), encoding="utf-8")
        os.chdir(self.root)

    def assert_vault_clean(self):
        result = Validator(self.vault).validate_all()
        self.assertTrue(result.is_clean, result.to_dict())

    def test_front_matter_escapes_title(self):
        block = front_matter('A "quoted": title — 1', ["a", "b"], "draft", date="2026-12")
        data = yaml.safe_load(block.split("---")[1])
        self.assertEqual(data["title"], 'A "quoted": title — 1')
        self.assertEqual((data["tags"], data["status"]), (["a", "b"], "draft"))

    def test_link_goes_after_last_list_link_and_only_once(self):
        page = self.vault / "archive" / "second.md"
        self.assertTrue(link_in_index(page, "note"))
        self.assertFalse(link_in_index(page, "note"))
        text = (self.vault / "archive" / "_index.md").read_text(encoding="utf-8")
        self.assertIn("- [[first]]\n- [[second]] — note\n\n## Related", text)

    def test_link_is_not_confused_by_a_longer_name(self):
        link_in_index(self.vault / "archive" / "health-2026-12.md")
        self.assertTrue(link_in_index(self.vault / "archive" / "health-2026.md"))

    def test_no_index_is_not_an_error(self):
        self.assertFalse(link_in_index(self.root / "page.md"))

    def test_reports_pass_the_check_and_rerun_replaces(self):
        with patch.object(wiki_report, "ARCHIVE", self.vault / "archive"):
            wiki_report.save_report("health", "2026-12-21", "old\n")
            page = wiki_report.save_report("health", "2026-12-21", "new\n")
            wiki_report.save_report("efficiency", "2026-12", "text\n")
        self.assertNotIn("old", page.read_text(encoding="utf-8"))
        self.assert_vault_clean()

    def test_agent_scores_have_front_matter(self):
        with patch.object(quality_tracker, "REPO_ROOT", self.root), \
                patch.object(quality_tracker, "DATA_DIR", self.root / "data"), \
                patch("argparse.ArgumentParser.parse_args",
                      return_value=argparse.Namespace(record_event=False, output="wiki/agent-scores.md", repo="")):
            quality_tracker.main()
        self.assertEqual(Validator(self.vault).validate_all().missing_frontmatter, [])

    def test_adr_scripts_pass_the_check(self):
        decisions = self.vault / "decisions"
        spec = importlib.util.spec_from_file_location("skill_generate_adr", SKILL_SCRIPT)
        skill = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(skill)
        handler = self.root / ".agent/mcp-server-agent-kit/main.go"
        handler.parent.mkdir(parents=True)
        handler.write_text("package main\n", encoding="utf-8")
        with patch.object(generate_adr, "ADR_DIR", decisions), patch.object(adr_drafter, "ADR_DIR", decisions), \
                patch.object(adr_generator, "DECISIONS_DIR", decisions), \
                patch.object(blameless_retro, "DECISIONS_DIR", decisions), \
                patch.object(skill, "ADR_DIR", decisions), patch.object(skill, "REPO_ROOT", self.root), \
                patch.object(auto_adr_drafter, "query_llm_safe", return_value=("# ADR\n", "ollama", {})):
            generate_adr.generate_adr('Use "C#" / Go', "context", "decision")
            self.assertEqual(adr_drafter.draft_adr()["count"], 1)
            adr_generator.create_adr_draft("module.py")
            skill.generate_adr("Skill Decision")
            auto_adr_drafter.draft_adr("conflict")
            blameless_retro._write_adr("db timeout", 2, "body", False)
        self.assertEqual(len(list(decisions.glob("*.md"))), 7)
        self.assert_vault_clean()

    def test_adr_observer_passes_the_check(self):
        bus = self.root / "context.json"
        bus.write_text(json.dumps({"objects": [{"type": "verification_result", "content": {
            "plan_id": "Fix #12: A/B plan", "title": "Plan", "verdict": {"status": "approved"}}}]}), encoding="utf-8")
        with patch.object(adr_observer, "BUS_FILE", bus), \
                patch.object(adr_observer, "DECISIONS_DIR", self.vault / "decisions"), \
                patch.object(adr_observer, "_trigger_wiki_sync"):
            self.assertTrue(adr_observer.process_bus_events())
        self.assertTrue((self.vault / "decisions" / "ADR-001-fix-12-a-b-plan.md").exists())
        self.assert_vault_clean()

    def test_workflows_write_reports_through_wiki_report(self):
        for name, step in (("self-driving-ops.yml", "health"), ("monthly-efficiency.yml", "efficiency")):
            path = REPO_ROOT / ".github/workflows" / name
            if not path.exists():
                self.skipTest("workflows are not part of the distributed kit")
            text = path.read_text(encoding="utf-8")
            self.assertIn(f"wiki_report.py --kind {step}", text)
            self.assertNotIn("> wiki/", text)

    def test_command_line(self):
        script = REPO_ROOT / ".agent/scripts/knowledge/wiki_report.py"
        run = subprocess.run(["python3", str(script), "--kind", "other", "--date", "x"], capture_output=True, text=True)
        self.assertEqual(run.returncode, 2)
        self.assertIn("invalid choice", run.stderr)


if __name__ == "__main__":
    unittest.main()
