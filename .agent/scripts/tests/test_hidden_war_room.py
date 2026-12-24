#!/usr/bin/env python3
import tempfile
import json
import unittest
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

# Antigravity Domain-Aware Import Logic
try:
    from lib.paths import REPO_ROOT
except ImportError:
    REPO_ROOT = Path(__file__).resolve().parents[3]
    sys.path.append(str(REPO_ROOT / ".agent" / "scripts"))
    for domain in ["health", "context", "delivery", "orchestration", "analysis", "models", "knowledge", "dev", "misc"]:
        sys.path.append(str(REPO_ROOT / ".agent" / "scripts" / domain))

import orchestration.hidden_war_room as war_room


# Shared stub response for all LLM calls
_STUB_RESP = '{"status": "approved", "confidence": 0.8, "conditions": [], "summary": "ok"}'


class TestHiddenWarRoom(unittest.TestCase):
    def setUp(self):
        # Debates record their progress on the bus: keep it out of the real one
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patcher = patch("context.debate_events.DEBATES_DIR", Path(tmp.name))
        patcher.start()
        self.addCleanup(patcher.stop)

    @patch('orchestration.hidden_war_room.query_llm_safe',
           return_value=(_STUB_RESP, "stub", {}))
    @patch('orchestration.hidden_war_room.bus_manager', new=None)
    def test_run_war_room_output(self, mock_llm, *_):
        """Verify the 4-role debate produces expected output structure."""
        intent = "build a new storage engine"
        with patch('builtins.print') as mock_print:
            result = war_room.run_war_room(intent)

        output = " ".join(str(call[0][0]) for call in mock_print.call_args_list if call[0])

        self.assertIn("Opening Hidden War Room", output)
        self.assertIn("[OPTIMIST]", output)
        self.assertIn("[SKEPTIC]", output)
        self.assertIn("[USER ADVOCATE]", output)
        self.assertIn("[ARBITRATOR]", output)
        self.assertIn("CONSENSUS", output)

        self.assertIsInstance(result, dict)
        self.assertIn("status", result)
        self.assertIn("confidence", result)

    def test_parse_verdict_valid_json(self):
        """Verify _parse_verdict extracts status/confidence from JSON block."""
        text = 'Some preamble {"status": "approved", "conditions": ["c1"], "confidence": 0.9, "summary": "ok"} end'
        v = war_room._parse_verdict(text, "test")
        self.assertEqual(v["status"], "approved")
        self.assertAlmostEqual(v["confidence"], 0.9)

    def test_parse_verdict_with_braces_around_and_inside(self):
        """A brace in the prose or in a string must not turn a rejection into the fallback."""
        verdict = {"status": "rejected", "conditions": ["use ${XDG_STATE_HOME:-~}"], "confidence": 0.88, "x": {"y": 1}}
        for text in (
            json.dumps(verdict),
            "Set `${HOME}` first.\n```json\n" + json.dumps(verdict, indent=2) + "\n```\nThen {done}.",
            json.dumps(verdict) + '\nAn approval would be {"status": "approved", "confidence": 1}.',
            '<think>{"status": "approved", "confidence": 1}</think>' + json.dumps(verdict),
            json.dumps({"verdict": verdict}),
        ):
            self.assertEqual(war_room._parse_verdict(text, "t"), {"summary": "", "risk_areas": [], **verdict})

    def test_a_doubtful_approval_is_not_taken(self):
        example = ' An approval would be {"status": "approved", "confidence": 1}'
        for real in (
            '{"status": "rejected", "confidence": 0.9,}',
            '{"Status": "rejected", "Confidence": 0.9}',
            "{'status': 'needs_revision', 'confidence': 0.9}",
            '{"verdict": {"status": "Rejected - unsafe", "confidence": 0.9}}',
        ):
            self.assertEqual(war_room._parse_verdict(real + example, "t")["status"], "conditional")

        text = '<think>{"status": "rejected"}</think>{"status": "approved", "confidence": 0.9}'
        self.assertEqual(war_room._parse_verdict(text, "t")["status"], "approved")

    def test_parse_verdict_keeps_a_think_tag_in_the_text(self):
        answer = '{"status": "rejected", "confidence": 0.9, "summary": "An unclosed <think> tag."}'
        self.assertEqual(war_room._parse_verdict(f"About <think>: {answer}", "t"), {"conditions": [], "risk_areas": [], **json.loads(answer)})

    def test_parse_verdict_shapes_what_is_printed(self):
        for summary in ({"a": "b"}, None):
            text = json.dumps({"status": "approved", "confidence": 0.8, "summary": summary, "conditions": 5})
            verdict = war_room._parse_verdict(text, "t")
            self.assertIsInstance(verdict["summary"], str)
            self.assertEqual(verdict["conditions"], ["5"])

    def test_veto_survives_a_code_fence_in_the_reason(self):
        answer = json.dumps({"veto": True, "severity": "hard", "alignment_score": 0.2, "veto_reason": "```x```"})
        veto = war_room.check_veto(f"I object {{strongly}}.\n```json\n{answer}\n```", None)
        self.assertEqual((veto.veto, veto.severity, veto.veto_reason), (True, "hard", "```x```"))

    def test_an_example_neither_hides_nor_makes_a_veto(self):
        real = json.dumps({"veto": True, "severity": "hard", "alignment_score": 0.2})
        calm = json.dumps({"veto": False, "alignment_score": 0.9})
        for text, expected in (
            (f"```json\n{real}\n```\nIf fixed: {calm}", True),
            (f"<think>{real}</think>{calm}", False),
            ('No objection. A veto would look like {"veto": true, "severity": "hard"}.', False),
        ):
            self.assertEqual(war_room.check_veto(text, None).veto, expected)

    def test_parse_verdict_fallback(self):
        """Verify _parse_verdict returns a fallback dict on malformed input."""
        v = war_room._parse_verdict("no json here at all", "some topic")
        self.assertIn("status", v)
        self.assertIn("confidence", v)


if __name__ == "__main__":
    unittest.main()
