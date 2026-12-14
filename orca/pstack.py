#!/usr/bin/env python3
"""Materialize pstack for Orca and resolve skill roles against the live host."""
import argparse
from datetime import datetime
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "pstack"
TREE = HERE / ".runtime"
STATE = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config") / "pstack-orca"
LEVELS = ["low", "medium", "high", "xhigh"]
PERSISTENT = "persistent"
BUDGETS = {"large": 0, "medium": 1, "small": 2}
PANELS = {"arena runners", "interrogate reviewers", "arena cross-judge pool"}
ALIASES = ("inherit-parent", "auto")
PLUGIN_NAME = "pstack-orca"
ENTRYPOINTS = {"automate-me", "poteto-mode", "setup-pstack", "poteto-help"}


def public_name(name):
    return f"orca-{name}"


def atomic_text(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
        tmp.write(content)
    os.replace(tmp.name, path)


def upstream_defaults():
    text = (SOURCE / "skills/setup-pstack/SKILL.md").read_text()
    block = text.split("# budget: large (xhigh)\n", 1)[1].split("\n```", 1)[0]
    return {role: values.split(", ") for role, values in
            (line.split(": ", 1) for line in block.splitlines())}


def orca(*args):
    cli = os.environ.get("ORCA_CLI_COMMAND") or ("orca-ide" if sys.platform.startswith("linux") else "orca")
    return [cli, *args]


def query(*args):
    p = subprocess.run(orca(*args, "--json"), capture_output=True, text=True)
    if p.returncode:
        raise ValueError(p.stderr.strip() or p.stdout.strip() or "Orca query failed")
    return json.loads(p.stdout)["result"]


class Catalog:
    def __init__(self, workspace):
        self.location = ["--worktree", workspace, "--environment", "local"]
        self.agents = [a["id"] for a in query("agent", "installed", *self.location)["agents"]]
        self.models = {}

    def entries(self, agent):
        if agent not in self.agents:
            raise ValueError(f"Orca does not list agent {agent!r} in this workspace")
        if agent not in self.models:
            self.models[agent] = {m["id"]: m for m in
                                  query("agent", "models", "--agent", agent, *self.location)["models"]}
        return self.models[agent]


def config_path():
    return Path(os.environ.get("PSTACK_ORCA_CONFIG") or STATE / "models.json")


def mode(action):
    identity = next((os.environ[k] for k in ("ORCA_AGENT_SESSION_ID", "ANTIGRAVITY_CONVERSATION_ID", "CODEX_THREAD_ID",
                                             "CLAUDE_SESSION_ID", "PSTACK_ORCA_SESSION_ID")
                     if os.environ.get(k)), None)
    if not identity:
        if action == "status":
            print("off (no stable session identity)")
            return
        raise ValueError("This host has no stable session ID; use a native sticky mode or conversation-only activation.")
    key = hashlib.sha256(identity.encode()).hexdigest()
    marker = STATE / "sessions" / key
    if action == "on":
        atomic_text(marker, "poteto-mode\n")
    elif action == "off":
        marker.unlink(missing_ok=True)
    print("on" if marker.exists() else "off")


def bind(path):
    tag = "<!-- pstack-orca session guard -->"
    previous = path.read_text() if path.exists() else ""
    adapter = HERE
    data = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
    current = data.resolve() / "pstack-orca/current/orca"
    if current.resolve() == HERE:
        adapter = current
    command = "python3 " + shlex.quote(str(adapter / "pstack.py")) + " mode status"
    guard = (f"{tag}\nAt the start of an Orca turn, run `{command}`. If it prints exactly "
             f"`on`, apply `{adapter / '.runtime/skills/poteto-mode/SKILL.md'}` to this turn. "
             "An explicit request to enter or exit the mode takes priority; run the same command "
             "with on or off. This changes only personal session state, even on a read-only investigation.\n")
    if tag in previous:
        start = previous.index(tag)
        generated = previous[start:].splitlines(keepends=True)[:2]
        if (len(generated) == 2 and generated[1].startswith("At the start of an Orca turn, run ")
                and generated[1].rstrip().endswith("even on a read-only investigation.")):
            old_guard = "".join(generated)
            if old_guard != guard:
                path.write_text(previous[:start] + guard + previous[start + len(old_guard):])
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as handle:
        handle.write(("\n\n" if previous else "") + guard)


def configuration():
    path = config_path()
    return json.loads(path.read_text()) if path.exists() else {"budget": "large", "roles": {}}


def structure(config, defaults):
    if not isinstance(config, dict) or set(config) != {"budget", "roles"}:
        raise ValueError("Configuration requires budget and roles")
    if config["budget"] not in BUDGETS or not isinstance(config["roles"], dict):
        raise ValueError("Invalid budget or roles")
    for role, seats in config["roles"].items():
        if role not in defaults or not isinstance(seats, list) or not seats:
            raise ValueError(f"Unknown role or empty seat list: {role}")
        if role not in PANELS and len(seats) != 1:
            raise ValueError(f"{role} takes one seat")
        for seat in seats:
            if seat in ALIASES:
                continue
            if not isinstance(seat, dict) or not isinstance(seat.get("agent"), str) or not seat["agent"]:
                raise ValueError(f"{role} needs an Orca agent or inherit-parent")
            if set(seat) - {"agent", "model", "effort", "vendor"} or any(not isinstance(v, str) or not v.strip() for v in seat.values()):
                raise ValueError(f"Invalid seat for {role}: {seat}")
            if "effort" in seat and ("model" not in seat or seat["effort"] not in (*LEVELS, PERSISTENT)):
                raise ValueError(f"{role} needs a model and a low/medium/high/xhigh base effort or Codex {PERSISTENT} mode")


def check_seat(seat, catalog):
    if seat in ALIASES:
        return
    agent = seat["agent"]
    if agent not in catalog.agents:
        raise ValueError(f"Agent {agent!r} is not installed here")
    if seat.get("effort") == PERSISTENT and agent != "codex":
        raise ValueError(f"Effort {PERSISTENT!r} requires agent 'codex', got {agent!r}")
    if "model" in seat and seat["model"] not in catalog.entries(agent):
        raise ValueError(f"Model {seat['model']!r} not listed by {agent}")
    if "effort" in seat:
        model = catalog.entries(agent)[seat["model"]]
        if seat["effort"] not in [e["value"] for e in (model.get("efforts") or [])]:
            raise ValueError(f"Effort {seat['effort']!r} is not supported by {seat['model']}")


def default_seat(slug, catalog):
    model = re.sub(r"-(low|medium|high|xhigh)(-fast)?$", "", slug)
    for agent in catalog.agents:
        try:
            models = catalog.entries(agent)
        except ValueError:
            continue
        for candidate in (slug, model):
            if candidate in models:
                return {"agent": agent, "model": candidate}
    raise ValueError(f"No catalog match for upstream default {slug}. Use /orca-setup-pstack to choose the role.")


def role_seat(args, config, defaults, catalog):
    role = args.role
    choices = config["roles"].get(role, defaults[role])
    if not 1 <= args.seat <= len(choices):
        raise ValueError(f"{role} has {len(choices)} seat(s)")
    seat = choices[args.seat - 1]
    slug = defaults[role][min(args.seat - 1, len(defaults[role]) - 1)]
    if role not in config["roles"]:
        seat = default_seat(seat, catalog)
    inherited = seat in ALIASES
    if inherited:
        if role == "arena cross-judge pool":
            raise ValueError("A parent alias is ineligible as cross-judge. Try the next pool entry.")
        if not args.parent_agent or not args.parent_model:
            raise ValueError("Inheritance requires the actual parent agent and model for a fresh Orca worker.")
        seat = {"agent": args.parent_agent, "model": args.parent_model}
        if args.parent_effort:
            seat["effort"] = args.parent_effort
    check_seat(seat, catalog)
    result = dict(seat)
    if role == "arena cross-judge pool":
        vendor = known_vendor(result.get("model", "")) or result.get("vendor")
        if not args.parent_vendor and result.get("model"):
            print("Parent vendor unknown: upstream allows an advisory judge. Report the vendor check as unverified.",
                  file=sys.stderr)
        elif not vendor or not args.parent_vendor or vendor.casefold() == args.parent_vendor.casefold():
            raise ValueError("Independent vendor unverified. Try the next eligible judge or report the gap.")
    if not inherited and "model" in seat and seat.get("effort") != PERSISTENT:
        base = seat.get("effort") or re.search(r"-(low|medium|high|xhigh)(?:-fast)?$", slug).group(1)
        target = LEVELS.index(base) - BUDGETS[config["budget"]]
        target += 0 if role in PANELS else args.adjust
        levels = LEVELS[:max(0, min(3, target)) + 1]
        model = catalog.entries(seat["agent"])[seat["model"]]
        supported = [e["value"] for e in (model.get("efforts") or [])]
        if supported:
            match = next((level for level in reversed(levels) if level in supported), None)
            if not match:
                raise ValueError("No supported effort at or below this budget")
            result["effort"] = match
    return result


def known_vendor(model):
    for prefix, vendor in [("gemini-", "google"), ("gpt-", "openai"), ("claude-", "anthropic"), ("deepseek-", "deepseek")]:
        if model.startswith(prefix):
            return vendor
    return None


def timestamp(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.utcoffset() is None:
        raise ValueError("History timestamps need a timezone offset")
    return parsed


def history(args):
    workspace = query("worktree", "show", "--worktree", "current")["worktree"]
    if args.cursor or args.since:
        if not args.query:
            raise ValueError("--cursor and --since apply to indexed history queries")
    if args.query:
        since = timestamp(args.since) if args.since else None
        status = query("search", "--index-status")
        result = {"enabled": status["enabled"], "phase": status.get("phase"), "hits": []}
        if not status["enabled"]:
            return result
        command = ["search", "--query", args.query, "--scope", "conversation", "--path",
                   workspace["path"], "--sort", "newest", "--limit", "50"]
        if args.since:
            command.extend(["--since", args.since])
        if args.cursor:
            command.extend(["--cursor", args.cursor])
        page = query(*command)
        for hit in page["hits"]:
            evidence = hit.get("evidence") or {}
            if hit.get("cwd") != workspace["path"] or evidence.get("role") not in ("user", "assistant"):
                continue
            # Orca's --since filters session updates, not the date of the matched turn.
            if since and (not evidence.get("timestamp") or timestamp(evidence["timestamp"]) < since):
                continue
            result["hits"].append({"sessionId": hit["sessionId"], "agent": hit["agent"],
                                   "evidence": evidence})
        result.update(page=page["page"], truncated=page.get("truncated"))
        return result

    listing = query("agent", "list", "--worktree", "id:" + workspace["id"])
    sessions = [row for row in listing["agents"] if row.get("worktreeId") == workspace["id"]
                and row.get("orcaSessionId")]
    if not args.session:
        fields = ("orcaSessionId", "agent", "kind", "updatedAt")
        return {"sessions": [{key: row.get(key) for key in fields} for row in sessions],
                "truncated": listing.get("truncated")}
    if not any(row["orcaSessionId"] == args.session for row in sessions):
        raise ValueError("Session is not listed in the current Orca workspace")
    transcript = query("agent", "read", "orca_session_id:" + args.session, "--limit", "100")
    return {"session": args.session, "agent": transcript["agent"], "limited": transcript["limited"],
            "entries": [entry for entry in transcript["entries"] if entry.get("kind") == "message"
                        and entry.get("role") in ("user", "assistant")]}


def build():
    shutil.copytree(SOURCE, TREE, dirs_exist_ok=True)
    for relative in ("plugin.json", ".cursor-plugin/plugin.json"):
        manifest = json.loads((SOURCE / relative).read_text())
        manifest["name"] = PLUGIN_NAME
        if "displayName" in manifest:
            manifest["displayName"] = PLUGIN_NAME
        manifest["repository"] = "https://github.com/hccnm/pstack-orca"
        manifest["homepage"] = manifest["repository"] + "/tree/main/orca"
        atomic_text(TREE / relative, json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    skills = sorted((SOURCE / "skills").glob("*/SKILL.md"))
    names = "|".join(re.escape(skill.parent.name) for skill in skills)
    # Slash invocations may be namespaced; leave filesystem paths and URLs intact.
    commands = re.compile(r"(?<![\w./:-])/(?:pstack:)?(" + names + r")(?![\w/-])")
    header = ("\n## Orca host\n\nBefore applying this skill, read "
              f"`{HERE / 'HOST.md'}`. The active pstack tree is `{TREE}`. "
              "Public skills in pstack-orca have the orca- prefix. Use the Orca README for installation "
              "and its host binding for all delegation and model settings.\n")
    for skill in skills:
        parts = skill.read_text().split("\n---\n", 1)
        if len(parts) != 2:
            raise ValueError(f"Missing frontmatter: {skill}")
        body = parts[1]
        if skill.parent.name == "poteto-mode":
            command = "python3 " + shlex.quote(str(HERE / "pstack.py")) + " mode"
            body = (f"On an explicit request to keep this mode active, run `{command} on`; "
                    f"on exit run `{command} off`. Both operate only on the current session.\n" + body)
        if skill.parent.name == "automate-me":
            body = (HERE / "AUTOMATE.md").read_text().replace(
                "<history-command>", "python3 " + shlex.quote(str(HERE / "pstack.py")) + " history") + "\n" + body
        if skill.parent.name == "setup-pstack":
            body = ((HERE / "SETUP.md").read_text() +
                    "\n## Upstream setup reference\n\nApply the Orca catalog, storage and dispatch bindings above.\n" + body)
        if skill.parent.name == "poteto-help":
            body = (f"For pstack-orca installation and setup, use `{HERE / 'README.md'}` and "
                    "`/orca-setup-pstack`. The Cursor and Claude marketplace commands below "
                    "install the separate upstream plugin and apply only to questions about that plugin.\n" + body)
        front = re.sub(r"^name: " + re.escape(skill.parent.name) + "$",
                       "name: " + public_name(skill.parent.name), parts[0], count=1, flags=re.M)
        if front == parts[0]:
            raise ValueError(f"Unexpected skill name in {skill}")
        dst = TREE / skill.relative_to(SOURCE)
        content = front + "\n---\n" + header + "\n" + body
        atomic_text(dst, commands.sub(lambda match: "/" + public_name(match[1]), content))
    # Remove obsolete generated files after an upstream rename or deletion.
    for path in sorted(TREE.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        if not (SOURCE / path.relative_to(TREE)).exists():
            path.rmdir() if path.is_dir() else path.unlink()
    for directory in (TREE, TREE / "skills/poteto-mode"):
        (directory / "HOST.md").symlink_to(HERE / "HOST.md")
    print(TREE)


def install(root, entrypoints):
    build()
    root = Path(root).expanduser()
    root.mkdir(parents=True, exist_ok=True)
    for skill in sorted((TREE / "skills").iterdir()):
        if not (skill / "SKILL.md").is_file():
            continue
        legacy = root / skill.name
        owned_legacy = legacy.is_symlink() and legacy.resolve() == skill.resolve()
        if entrypoints and skill.name not in ENTRYPOINTS and not owned_legacy:
            continue
        dest = root / public_name(skill.name)
        if not (dest.is_symlink() and dest.resolve() == skill.resolve()):
            if dest.exists() or dest.is_symlink():
                print(f"Existing entry kept: {dest}", file=sys.stderr)
                continue
            dest.symlink_to(skill, target_is_directory=True)
        if owned_legacy:
            legacy.unlink()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="operation", required=True)
    sub.add_parser("build")
    installer = sub.add_parser("install")
    installer.add_argument("skills_directory")
    installer.add_argument("--entrypoints", action="store_true", help="Link the default public skills: " + ", ".join(map(public_name, sorted(ENTRYPOINTS))))
    sub.add_parser("show")
    hist = sub.add_parser("history", help="Read conversation evidence from the current Orca workspace")
    source = hist.add_mutually_exclusive_group()
    source.add_argument("--session", help="Orca session ID from the scoped listing")
    source.add_argument("--query", help="Search indexed conversation evidence")
    hist.add_argument("--since", help="ISO 8601 cutoff for indexed evidence")
    hist.add_argument("--cursor", help="Next page of the same indexed query")
    sub.add_parser("defaults")
    sub.add_parser("mode").add_argument("action", choices=("on", "off", "status"))
    sub.add_parser("bind").add_argument("instructions", type=Path)
    catalog_parser = sub.add_parser("catalog")
    catalog_parser.add_argument("--agent")
    for name in ("catalog", "configure", "resolve", "start"):
        c = catalog_parser if name == "catalog" else sub.add_parser(name)
        c.add_argument("--catalog-worktree")
        if name == "configure":
            c.add_argument("file", type=Path)
        if name in ("resolve", "start"):
            c.add_argument("role", choices=upstream_defaults())
            c.add_argument("--seat", type=int, default=1)
            c.add_argument("--parent-agent")
            c.add_argument("--parent-model")
            c.add_argument("--parent-effort")
            c.add_argument("--parent-vendor")
            c.add_argument("--adjust", type=int, default=0, choices=range(-3, 2))
        if name == "start":
            c.add_argument("--spec-file", required=True, type=Path)
            c.add_argument("--worktree", default="current")
            c.add_argument("--delegate", choices=["poteto-agent", "comment-sicko", "generalPurpose"], default="poteto-agent")
    args = p.parse_args()
    if args.operation == "build":
        return build()
    if args.operation == "install":
        return install(args.skills_directory, args.entrypoints)
    if args.operation == "history":
        print(json.dumps(history(args), ensure_ascii=False))
        return
    if args.operation == "mode":
        return mode(args.action)
    if args.operation == "bind":
        return bind(args.instructions)
    defaults = upstream_defaults()
    if args.operation == "defaults":
        print(json.dumps(defaults, indent=2))
        return
    config = configuration() if args.operation != "configure" else json.loads(args.file.read_text())
    structure(config, defaults)
    if args.operation == "show":
        print(json.dumps(config, indent=2))
        return
    workspace = getattr(args, "worktree", "current")
    catalog = Catalog(args.catalog_worktree or ("current" if workspace in ("new-child", "new-top-level") else workspace))
    if args.operation == "catalog":
        print(json.dumps(list(catalog.entries(args.agent).values()) if args.agent else catalog.agents, indent=2))
        return
    if args.operation == "configure":
        for seats in config["roles"].values():
            for seat in seats:
                check_seat(seat, catalog)
        atomic_text(config_path(), json.dumps(config, indent=2) + "\n")
        print(config_path())
        return
    seat = role_seat(args, config, defaults, catalog)
    if args.operation == "resolve":
        print(json.dumps(seat))
        return
    if not (TREE / "skills/poteto-mode/SKILL.md").exists():
        raise ValueError("Run build first")
    worker = TREE / "skills/poteto-mode/worker.md"
    brief = f"Read {worker} before anything else.\nRead {HERE / 'HOST.md'} for the Orca binding.\n"
    brief += ("Report exact evidence using Orca worker_done with --body-file. "
              "Put the literal text in the file using a file-writing tool.\n")
    if args.delegate != "generalPurpose":
        brief += f"Read {TREE / 'agents' / (args.delegate + '.md')}.\n"
    if args.delegate == "poteto-agent":
        brief += f"The poteto-mode skill is {TREE / 'skills/poteto-mode/SKILL.md'}.\n"
    brief += args.spec_file.read_text()
    command = orca("orchestration", "worker-start", "--environment", "local",
                   "--worktree", args.worktree, "--agent", seat["agent"], "--spec-file", "-", "--json")
    for key in ("model", "effort"):
        if key in seat:
            command.extend(["--" + key, seat[key]])
    raise SystemExit(subprocess.run(command, input=brief, text=True).returncode)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError) as error:
        sys.exit(str(error))
