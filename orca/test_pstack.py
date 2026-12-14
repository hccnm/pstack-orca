import argparse
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pstack


class ExampleHost:
    agents = ["example", "second", "codex"]

    def entries(self, agent):
        models = {name: {"efforts": [{"value": e} for e in pstack.LEVELS]} for name in
                  ["sample", "gemini-test", "claude-opus-5-5", "gpt-6.3-astra", "gpt-6.2-astra"]}
        # Advertise the same capability on other agents to exercise the Codex restriction.
        models["gpt-6.3-astra"]["efforts"].append({"value": "persistent"})
        return models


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

    def test_persistent_is_explicit_and_model_specific(self):
        seat = {"agent": "codex", "model": "gpt-6.3-astra", "effort": "persistent"}
        for budget in pstack.BUDGETS:
            for adjust in range(-3, 2):
                with self.subTest(budget=budget, adjust=adjust):
                    self.assertEqual(self.resolve(budget=budget, seats=[seat], adjust=adjust), seat)
        panel = [dict(seat, effort="high"), seat]
        self.assertEqual(self.resolve("arena runners", "small", panel, seat=1)["effort"], "low")
        self.assertEqual(self.resolve("arena runners", "small", panel, seat=2), seat)
        with self.assertRaisesRegex(ValueError, "persistent.*not supported.*gpt-6.2-astra"):
            self.resolve(seats=[dict(seat, model="gpt-6.2-astra")])
        with self.assertRaisesRegex(ValueError, "persistent.*codex"):
            self.resolve(seats=[dict(seat, agent="example")])

    def test_inherited_persistent_requires_codex_and_model_support(self):
        for alias in pstack.ALIASES:
            with self.subTest(alias=alias):
                parent = dict(parent_agent="codex", parent_model="gpt-6.3-astra", parent_effort="persistent")
                self.assertEqual(self.resolve(seats=[alias], **parent)["effort"], "persistent")
                with self.assertRaisesRegex(ValueError, "persistent.*codex"):
                    self.resolve(seats=[alias], **dict(parent, parent_agent="second"))
                with self.assertRaisesRegex(ValueError, "persistent.*not supported"):
                    self.resolve(seats=[alias], **dict(parent, parent_model="gpt-6.2-astra"))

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

    def test_history_limits_transcript_reads_to_current_worktree(self):
        workspace = {"worktree": {"id": "repo::/a", "path": "/a"}}
        listing = {"agents": [{"orcaSessionId": "foreign", "worktreeId": "repo::/b"},
                              {"orcaSessionId": "local", "worktreeId": "repo::/a"}]}
        args = argparse.Namespace(query=None, since=None, cursor=None, session="foreign")
        with patch.object(pstack, "query", side_effect=[workspace, listing]) as host:
            with self.assertRaisesRegex(ValueError, "not listed"):
                pstack.history(args)
            self.assertEqual(host.call_count, 2)
        args.session = "local"
        user = {"kind": "message", "role": "user", "text": "review separately"}
        transcript = {"agent": "another-cli", "limited": True, "entries": [user, {"kind": "tool"}]}
        with patch.object(pstack, "query", side_effect=[workspace, listing, transcript]) as host:
            result = pstack.history(args)
            self.assertEqual(result["entries"], [user])
            self.assertTrue(result["limited"])
            host.assert_called_with("agent", "read", "orca_session_id:local", "--limit", "100")

    def test_history_search_filters_evidence_and_preserves_coverage(self):
        workspace = {"worktree": {"id": "repo::/a", "path": "/a"}}
        args = argparse.Namespace(query="review", cursor="page2", since="2026-12-01T00:00:00Z", session=None)
        current = {"cwd": "/a", "sessionId": "session", "agent": "any-cli", "evidence": {
            "role": "user", "timestamp": args.since, "snippet": "review"}}
        page = {"hits": [current, dict(current, cwd="/ab"), dict(current, evidence={"role": "user"}),
                         dict(current, evidence=dict(current["evidence"], timestamp="2026-11-29T10:00:00Z"))],
                "page": {"hasMore": True, "cursor": "page3"}, "truncated": {"snippets": 1}}
        with patch.object(pstack, "query", side_effect=[workspace, {"enabled": True, "phase": "degraded"}, page]) as host:
            result = pstack.history(args)
            self.assertEqual([hit["evidence"] for hit in result["hits"]], [current["evidence"]])
            self.assertEqual(result["page"], page["page"])
            self.assertEqual(result["phase"], "degraded")
            host.assert_called_with("search", "--query", "review", "--scope", "conversation", "--path",
                                    "/a", "--sort", "newest", "--limit", "50", "--since", args.since,
                                    "--cursor", "page2")
        with patch.object(pstack, "query", side_effect=[workspace, {"enabled": False}]) as host:
            self.assertFalse(pstack.history(args)["enabled"])
            self.assertEqual(host.call_count, 2)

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
                    self.assertIn("\nname: orca-" + src.parent.name + "\n", generated.split("\n---\n", 1)[0] + "\n")
                    self.assertIn("## Orca host", generated)
                    self.assertTrue(generated.replace("/orca-", "/").endswith(original[1].replace("/pstack:", "/")), src)
                elif src.relative_to(pstack.SOURCE).as_posix() in ("plugin.json", ".cursor-plugin/plugin.json"):
                    self.assertEqual(json.loads(out.read_text())["name"], "pstack-orca")
                    self.assertEqual(json.loads(src.read_text())["name"], "pstack")
                else:
                    self.assertEqual(src.read_bytes(), out.read_bytes(), str(src))

    def test_install_migrates_only_links_owned_by_this_checkout(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(pstack, "TREE", Path(tmp) / "runtime"), contextlib.redirect_stdout(io.StringIO()):
            root = Path(tmp) / "installed"
            root.mkdir()
            upstream = root / "poteto-mode"
            upstream.symlink_to(pstack.SOURCE / "skills/poteto-mode", target_is_directory=True)
            (root / "setup-pstack").symlink_to(pstack.TREE / "skills/setup-pstack", target_is_directory=True)
            (root / "arena").symlink_to(pstack.TREE / "skills/arena", target_is_directory=True)
            pstack.install(root, True)
            pstack.install(root, True)
            self.assertEqual(upstream.resolve(), pstack.SOURCE / "skills/poteto-mode")
            self.assertEqual({p.name for p in root.iterdir()}, {
                "poteto-mode", "orca-poteto-mode", "orca-setup-pstack", "orca-poteto-help", "orca-automate-me", "orca-arena"})
            self.assertIn("name: orca-poteto-mode\n", (root / "orca-poteto-mode/SKILL.md").read_text())
            help_text = (root / "orca-poteto-help/SKILL.md").read_text()
            self.assertIn("[`/orca-setup-pstack`](../setup-pstack/SKILL.md)", help_text)
            pstack.install(root, False)
            self.assertEqual(len(list(root.glob("orca-*"))), len(list(pstack.SOURCE.glob("skills/*/SKILL.md"))))


if __name__ == "__main__":
    unittest.main()
