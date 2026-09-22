#!/usr/bin/env python3

import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).resolve().parents[1] / "hooks" / "codex-model-advisor.py"
SPEC = importlib.util.spec_from_file_location("codex_model_advisor", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class ClassifierTests(unittest.TestCase):
    def test_codex_safe_override_token_requires_a_boundary(self):
        self.assertTrue(MODULE.is_override_prompt("mm:keep Implement this.", "mm:keep"))
        self.assertTrue(MODULE.is_override_prompt("  MM:KEEP", "mm:keep"))
        self.assertFalse(MODULE.is_override_prompt("mm:keeper is a name", "mm:keep"))
        self.assertFalse(MODULE.is_override_prompt("! Implement this.", "mm:keep"))

    def test_architecture_uses_complex_tier(self):
        role, confidence, _ = MODULE.classify(
            "Develop a plan for a cross-platform authentication architecture."
        )
        self.assertEqual(role, "complex")
        self.assertGreaterEqual(confidence, 0.9)

    def test_approved_plan_uses_balanced_execution_tier(self):
        role, confidence, _ = MODULE.classify("Implement the approved plan.")
        self.assertEqual(role, "balanced")
        self.assertGreaterEqual(confidence, 0.9)

    def test_lets_do_it_is_handoff(self):
        role, _, _ = MODULE.classify("Okay, let's do it.")
        self.assertEqual(role, "balanced")

    def test_simple_git_status_uses_simple(self):
        role, confidence, _ = MODULE.classify("git status")
        self.assertEqual(role, "simple")
        self.assertGreaterEqual(confidence, 0.9)

    def test_security_uses_complex_tier(self):
        role, _, _ = MODULE.classify("Implement the OAuth security migration.")
        self.assertEqual(role, "complex")

    def test_narrow_single_file_change_uses_fast_tier(self):
        role, confidence, _ = MODULE.classify("Fix this single-file copy change.")
        self.assertEqual(role, "fast")
        self.assertGreaterEqual(confidence, 0.9)

    def test_critical_incident_uses_frontier(self):
        role, confidence, _ = MODULE.classify(
            "Investigate this critical production data loss incident."
        )
        self.assertEqual(role, "frontier")
        self.assertGreaterEqual(confidence, 0.95)

    def test_uncertain_prompt_does_not_force_route(self):
        role, confidence, _ = MODULE.classify("What do you think?")
        self.assertIsNone(role)
        self.assertEqual(confidence, 0.0)


class HookProtocolTests(unittest.TestCase):
    def run_hook(self, payload):
        with tempfile.TemporaryDirectory() as runtime_dir:
            environment = os.environ.copy()
            environment["CODEX_MODEL_ROUTER_DIR"] = runtime_dir
            result = subprocess.run(
                ["/usr/bin/python3", str(MODULE_PATH)],
                input=json.dumps(payload),
                text=True,
                capture_output=True,
                check=False,
                env=environment,
            )
            log_path = Path(runtime_dir) / "routing.ndjson"
            log_text = log_path.read_text() if log_path.exists() else ""
            return result, log_text

    def test_mismatch_blocks_with_codex_hook_shape(self):
        prompt = "Implement the approved plan."
        result, log_text = self.run_hook(
            {
                "hook_event_name": "UserPromptSubmit",
                "session_id": "protocol-step-down",
                "turn_id": "1",
                "model": "gpt-5.6-sol",
                "prompt": prompt,
            }
        )
        self.assertEqual(result.returncode, 0)
        output = json.loads(result.stdout)
        self.assertEqual(output["decision"], "block")
        self.assertIn("gpt-5.6-terra", output["reason"])
        self.assertNotIn(prompt, log_text)

    def test_matching_model_allows_with_no_stdout(self):
        result, _ = self.run_hook(
            {
                "hook_event_name": "UserPromptSubmit",
                "session_id": "protocol-match",
                "turn_id": "2",
                "model": "gpt-5.6-terra",
                "prompt": "Implement the approved plan.",
            }
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")

    def test_frontier_prompt_recommends_gpt_6_astra(self):
        prompt = "Investigate this critical production data loss incident."
        result, log_text = self.run_hook(
            {
                "hook_event_name": "UserPromptSubmit",
                "session_id": "protocol-frontier-upgrade",
                "turn_id": "frontier-1",
                "model": "gpt-5.6-sol",
                "prompt": prompt,
            }
        )
        self.assertEqual(result.returncode, 0)
        output = json.loads(result.stdout)
        self.assertEqual(output["decision"], "block")
        self.assertIn("gpt-6-astra", output["reason"])
        self.assertIn("xhigh reasoning", output["reason"])
        self.assertNotIn(prompt, log_text)

    def test_matching_gpt_6_astra_allows_frontier_prompt(self):
        result, _ = self.run_hook(
            {
                "hook_event_name": "UserPromptSubmit",
                "session_id": "protocol-frontier-match",
                "turn_id": "frontier-2",
                "model": "gpt-6-astra",
                "prompt": "Investigate this critical production data loss incident.",
            }
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")

    def test_gpt_6_astra_steps_down_for_routine_implementation(self):
        result, _ = self.run_hook(
            {
                "hook_event_name": "UserPromptSubmit",
                "session_id": "protocol-astra-step-down",
                "turn_id": "frontier-3",
                "model": "gpt-6-astra",
                "prompt": "Implement the approved plan.",
            }
        )
        self.assertEqual(result.returncode, 0)
        output = json.loads(result.stdout)
        self.assertEqual(output["decision"], "block")
        self.assertIn("gpt-5.6-terra", output["reason"])

    def test_mm_keep_override_allows_selected_model_and_logs_no_prompt_text(self):
        prompt = "mm:keep Implement the approved plan."
        result, log_text = self.run_hook(
            {
                "hook_event_name": "UserPromptSubmit",
                "session_id": "protocol-override",
                "turn_id": "3",
                "model": "gpt-5.6-sol",
                "prompt": prompt,
            }
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn('"event":"override"', log_text)
        self.assertNotIn(prompt, log_text)

    def test_malformed_input_fails_open(self):
        with tempfile.TemporaryDirectory() as runtime_dir:
            environment = os.environ.copy()
            environment["CODEX_MODEL_ROUTER_DIR"] = runtime_dir
            result = subprocess.run(
                ["/usr/bin/python3", str(MODULE_PATH)],
                input="{not-json",
                text=True,
                capture_output=True,
                check=False,
                env=environment,
            )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
