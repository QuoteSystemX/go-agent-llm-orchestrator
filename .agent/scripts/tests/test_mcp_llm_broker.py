#!/usr/bin/env python3
import unittest
import json
import os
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

from lib.llm_client import call_mcp_broker, query_llm, query_llm_safe

class TestMCPLlmBroker(unittest.TestCase):
    
    @patch('subprocess.run')
    def test_call_mcp_broker_success(self, mock_run):
        mock_proc = MagicMock()
        mock_proc.returncode = 0
        
        response_data = {
            "response": "Hello world from Go!",
            "source": "ollama",
            "model": "qwen2.5-coder:14b",
            "stats": {"cached": False}
        }
        mock_proc.stdout = json.dumps(response_data)
        mock_run.return_value = mock_proc
        
        res = call_mcp_broker("execute_prompt", {"prompt": "hello"})
        self.assertEqual(res["response"], "Hello world from Go!")
        self.assertEqual(res["source"], "ollama")
        self.assertEqual(res["model"], "qwen2.5-coder:14b")

    @patch('lib.llm_client.is_http_broker_alive', return_value=False)
    @patch('lib.llm_client.call_mcp_broker')
    def test_query_llm_safe_success(self, mock_call, mock_alive):
        # is_http_broker_alive must be mocked False — otherwise this test is
        # environment-dependent: whenever a real broker is reachable on
        # localhost:11436, query_llm_safe takes the HTTP path and bypasses
        # call_mcp_broker entirely, hitting a live LLM instead of the mock.
        mock_call.return_value = {
            "response": "Success!",
            "source": "antigravity",
            "model": "gemini-3-flash",
            "stats": {"cached": True}
        }

        text, source, stats = query_llm_safe("test prompt")
        self.assertEqual(text, "Success!")
        self.assertEqual(source, "antigravity")
        self.assertEqual(stats["model"], "gemini-3-flash")
        self.assertTrue(stats["cached"])

    @patch('lib.llm_client.is_http_broker_alive', return_value=False)
    @patch('lib.llm_client.call_mcp_broker', side_effect=Exception("binary error"))
    def test_query_llm_safe_fallback_to_stub(self, mock_call, mock_alive):
        text, source, stats = query_llm_safe("test prompt", default_model="stub-model")
        self.assertTrue(text.startswith("⚠️ [LLM Unavailable]"))
        self.assertEqual(source, "stub")
        self.assertEqual(stats["model"], "stub-model")

    @patch('lib.llm_client.is_http_broker_alive', return_value=True)
    @patch('lib.llm_client.call_mcp_broker', side_effect=RuntimeError("no model"))
    @patch('urllib.request.urlopen')
    def test_broker_error_text_is_a_failed_call(self, mock_open, mock_call, mock_alive):
        # The HTTP server of the broker answers a failed call with status 200
        # and this text in place of the model's answer.
        body = {"choices": [{"message": {"content": "⚠️ **[mcp-llm-broker Error]**: no such host"}}]}
        mock_open.return_value.__enter__.return_value.read.return_value = json.dumps(body).encode()

        text, source, _ = query_llm_safe("test prompt")
        self.assertEqual(source, "stub")
        self.assertNotIn("mcp-llm-broker Error", text)

        _, stats = query_llm("test prompt", "auto")
        self.assertIn("error", stats)

    @patch('lib.llm_client.is_http_broker_alive', return_value=True)
    @patch('urllib.request.urlopen')
    def test_http_answer_names_who_answered(self, mock_open, mock_alive):
        body = {"model": "sonnet", "provider": "claude-code",
                "choices": [{"message": {"content": "answer"}}]}
        read = mock_open.return_value.__enter__.return_value.read

        read.return_value = json.dumps(body).encode()
        text, source, stats = query_llm_safe("test prompt")
        self.assertEqual((text, source, stats["model"]), ("answer", "claude-code", "sonnet"))

        # A broker built before the field existed
        del body["provider"]
        read.return_value = json.dumps(body).encode()
        self.assertEqual(query_llm_safe("test prompt")[1], "http-broker")

    @patch('lib.llm_client.is_http_broker_alive', return_value=False)
    @patch('lib.llm_client.call_mcp_broker')
    def test_query_llm_names_who_answered(self, mock_call, mock_alive):
        mock_call.return_value = {"response": "r", "source": "claude-code", "model": "sonnet"}
        text, stats = query_llm("test prompt", "qwen")
        self.assertEqual((text, stats["provider"], stats["model"]), ("r", "claude-code", "sonnet"))

if __name__ == "__main__":
    unittest.main()
