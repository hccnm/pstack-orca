import argparse
import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pstack


class ExampleHost:
    agents = ["example", "second"]

    def entries(self, agent):
        return {name: {"efforts": [{"value": e} for e in pstack.LEVELS]} for name in
                ["sample", "gemini-test", "claude-opus-5-5"]}


class AdapterTest(unittest.TestCase):
    def resolve(self, role="bug-fix", budget="large", seats=None, **options):
        args = dict(role=role, seat=1, adjust=0, parent_agent=None, parent_model=None,
                    parent_effort=None, parent_vendor=None)
        args.update(options)
        config = {"budget": budget, "roles": {role: seats} if seats else {}}
        defaults = pstack.upstream_defaults()
        pstack.structure(config, defaults)
        return pstack.role_seat(argparse.Namespace(**args), config, defaults, ExampleHost())

    def test_budget_shifts_relative_to_each_seat(self):
        seat = {"agent": "example", "model": "sample"}
        for budget, effort in zip(pstack.BUDGETS, ["xhigh", "high", "medium"]):
            self.assertEqual(self.resolve(budget=budget, seats=[seat])["effort"], effort)
        self.assertEqual(self.resolve("arena runners", "small", [seat, seat], seat=2, adjust=1)["effort"], "low")
        self.assertEqual(self.resolve(budget="small", seats=[seat], adjust=-3)["effort"], "low")
        self.assertEqual(self.resolve(budget="medium", seats=[dict(seat, effort="high")])["effort"], "medium")

    def test_any_discovered_agent_and_default_resolution(self):
        self.assertEqual(self.resolve(seats=[{"agent": "second"}]), {"agent": "second"})
        self.assertEqual(self.resolve()["model"], "claude-opus-5-5")
        with self.assertRaises(ValueError):
            self.resolve(seats=[{"agent": "second", "model": "absent"}])

    def test_parent_and_vendor(self):
        self.assertEqual(self.resolve(seats=["auto"], parent_agent="second", parent_model="sample"),
                         {"agent": "second", "model": "sample"})
        for seat in ["auto", {"agent": "second", "model": "sample"},
                     {"agent": "second", "model": "gemini-test"}]:
            with self.assertRaises(ValueError):
                self.resolve("arena cross-judge pool", seats=[seat], parent_vendor="google")
        result = self.resolve("arena cross-judge pool", seats=[{"agent": "second", "model": "gemini-test"}],
                              parent_vendor="anthropic")
        self.assertEqual(result["agent"], "second")

    def test_session_guard(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(pstack, "STATE", Path(tmp)):
            with patch.dict(os.environ, {"ORCA_AGENT_SESSION_ID": "one"}), contextlib.redirect_stdout(io.StringIO()) as output:
                pstack.mode("on")
                with patch.dict(os.environ, {"ORCA_AGENT_SESSION_ID": "two"}):
                    pstack.mode("status")
                pstack.mode("status")
                pstack.mode("off")
                self.assertEqual(output.getvalue().splitlines(), ["on", "off", "on", "off"])
            path = Path(tmp) / "instructions.md"
            path.write_text("Existing rules.\n")
            pstack.bind(path)
            once = path.read_text()
            pstack.bind(path)
            self.assertEqual(path.read_text(), once)
            self.assertTrue(once.startswith("Existing rules.\n"))

    def test_generated_workflows_match_source(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(pstack, "TREE", Path(tmp) / "runtime"):
            with contextlib.redirect_stdout(io.StringIO()):
                pstack.build()
            for src in pstack.SOURCE.rglob("*"):
                if not src.is_file():
                    continue
                out = pstack.TREE / src.relative_to(pstack.SOURCE)
                if src.name == "SKILL.md" and src.parent.parent == pstack.SOURCE / "skills":
                    original = src.read_text().split("\n---\n", 1)
                    generated = out.read_text()
                    self.assertTrue(generated.startswith(original[0] + "\n---\n"))
                    self.assertIn("## Orca host", generated)
                    self.assertTrue(generated.endswith(original[1]))
                else:
                    self.assertEqual(src.read_bytes(), out.read_bytes(), str(src))


if __name__ == "__main__":
    unittest.main()
