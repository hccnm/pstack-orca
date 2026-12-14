# pstack-orca Operations & CLI Guide

[English](README.md) · [简体中文](README.zh-CN.md) · [Project Home](../README.md)

Launch `orca-poteto-mode` from any CLI session that can invoke the Orca CLI. The active session acts as the coordinator — choosing the playbook, deciding when to delegate, and independently verifying every result — while role bindings can target any other CLI supported by Orca in the current workspace.

---

## Prerequisites

- **Python 3.8+** (required for `shutil.copytree(..., dirs_exist_ok=True)`)
- **Orca CLI** supporting `agent installed`, `agent models`, and `orchestration worker-start`
  - Uses `orca` by default on macOS/Windows and `orca-ide` on Linux
  - Override the binary name with the `ORCA_CLI_COMMAND` environment variable

---

## Installation, Upgrade & Uninstall

### Install or upgrade via npm

Run this command with Node.js and npm installed:

```sh
npx --yes pstack-orca@latest install
```

The default skills directory is `~/.agents/skills`. For Claude Code, append `--skills-dir ~/.claude/skills`. Run the same command to upgrade.

### Build and install from source

Run from the repository root:

```sh
python3 orca/pstack.py build
python3 orca/pstack.py install --entrypoints ~/.agents/skills
```

- `build` materializes `orca/.runtime/` directly from [`../pstack/`](../pstack/) and prints the generated directory path.
- `install --entrypoints <skills-dir>` symlinks the four entry-point skills — **`orca-poteto-mode`**, **`orca-setup-pstack`**, **`orca-poteto-help`**, and **`orca-automate-me`** — into `<skills-dir>`.
  - Claude Code: `~/.claude/skills`
  - Antigravity CLI: its configured skills directory
  - Shared / other hosts: `~/.agents/skills` or the host's own skills path
- Omit `--entrypoints` to symlink all 60 `orca-*` skills.
- Every public skill uses the `orca-` prefix under the `pstack-orca` plugin namespace. Re-running `install` migrates legacy symlinks that point into this checkout while leaving upstream `pstack` and third-party installations untouched.

Run `/orca-automate-me` in the Orca workspace whose working habits you want to capture. It reads available conversations and indexed snippets from that workspace, then asks which recurring preferences to keep.

### Launching in Your CLI

Reopen your CLI session inside an Orca-managed workspace and select `orca-setup-pstack` or `orca-poteto-mode` via the host's skill picker (slash or host-specific prefix).

If your CLI has no skill picker, instruct the coordinator directly to read:

```text
<printed-build-dir>/skills/poteto-mode/SKILL.md
```

### Upgrade a source installation

Pull the latest changes in your existing checkout and re-run `build`:

```sh
python3 orca/pstack.py build
```

Existing symlinks into `orca/.runtime/` remain valid automatically; deleted or renamed upstream files are pruned during `build`.

### Uninstalling

Remove the `orca-*` symlinks in your skills directory that point to this checkout's `orca/.runtime/skills/` directory. Personal settings live outside the repository under `~/.config/pstack-orca/`.

---

## Roles, Budgets & Model Configuration

Run **`orca-setup-pstack`** inside an Orca-managed workspace to configure roles interactively. It reads installed agents and models from Orca, displays upstream defaults, asks for your reasoning budget and role overrides, validates entries against the live catalog, and saves them atomically.

### Reasoning Budgets

Budgets shift each seat's own base effort down along the 4-level ladder (`low` ← `medium` ← `high` ← `xhigh`):

| Budget | Effort Shift | Example (`xhigh` base) | Example (`high` base) |
| --- | --- | --- | --- |
| `large` (default) | `0` (keep base) | `xhigh` | `high` |
| `medium` | `-1` step | `high` | `medium` |
| `small` | `-2` steps | `medium` | `low` |

- Unconfigured roles fall back to upstream defaults matched against your live Orca catalog. If an upstream default model is absent in your catalog, choose a replacement via `orca-setup-pstack`.
- Switching the coordinator CLI requires no changes to your personal config.

### Seat Types

Each role maps to a list of seats (1 seat for single-role slots; an ordered list for panel roles `arena runners`, `arena cross-judge pool`, and `interrogate reviewers`):

| Seat Format | Behavior |
| --- | --- |
| `{"agent": "<id>", "model": "<model-id>", "effort": "<base>"}` | Explicit agent + model + optional base effort (`low` / `medium` / `high` / `xhigh`), scaled by budget |
| `{"agent": "codex", "model": "gpt-6.3-astra", "effort": "persistent"}` | Only available with the `codex` agent when `catalog --agent codex` lists `persistent` for that model. Budgets and effort adjustments leave this mode unchanged. |
| `{"agent": "<id>"}` | Uses the agent CLI's own default model & config (for CLIs without enumerable models; explicit budget scaling does not apply) |
| `"inherit-parent"` or `"auto"` | Inherits the coordinator's actual agent and model (ineligible for `arena cross-judge pool`) |
| `{"agent": "<id>", "model": "<route>", "vendor": "<vendor>"}` | Explicit vendor declaration for gateway routes used in `arena cross-judge pool` (known prefixes `gemini-`, `gpt-`, `claude-`, `deepseek-` are detected automatically) |

### Configuration File (`models.json`)

- Default path: `~/.config/pstack-orca/models.json`
- Respects `XDG_CONFIG_HOME` (`$XDG_CONFIG_HOME/pstack-orca/models.json`)
- Override for testing or profiles via `PSTACK_ORCA_CONFIG`

Example `models.json`:

```json
{
  "budget": "medium",
  "roles": {
    "bug-fix": [
      { "agent": "codex", "model": "gpt-6-luna", "effort": "xhigh" }
    ],
    "judgment and prose": ["inherit-parent"],
    "arena cross-judge pool": [
      { "agent": "codex", "model": "gpt-6-luna" },
      { "agent": "claude", "model": "gateway-route-name", "vendor": "deepseek" }
    ]
  }
}
```

Inspect catalog and resolution directly from the shell:

```sh
python3 orca/pstack.py catalog
python3 orca/pstack.py catalog --agent <agent-id>
python3 orca/pstack.py defaults
python3 orca/pstack.py show
python3 orca/pstack.py resolve 'bug-fix'
```

---

## One-Shot vs. Persistent Session Mode

### One-Shot (Default)

Invoking `orca-poteto-mode` applies only to the current task. Every new session starts with persistent mode **off**.

### Per-Session Persistent Mode

- **Enable:** tell the coordinator *"keep `orca-poteto-mode` on for this session"* (triggers `python3 orca/pstack.py mode on`).
- **Disable:** tell the coordinator *"exit `orca-poteto-mode`"* (triggers `python3 orca/pstack.py mode off`).

State markers are stored under `~/.config/pstack-orca/sessions/<sha256(session-id)>` using the first available session ID environment variable (`ORCA_AGENT_SESSION_ID`, `ANTIGRAVITY_CONVERSATION_ID`, `CODEX_THREAD_ID`, `CLAUDE_SESSION_ID`, `PSTACK_ORCA_SESSION_ID`), isolating each session completely.

### Reloading After Context Compaction (`bind`)

For hosts that reload a project instruction file on every turn or after context compaction, append the session guard with `bind`:

```sh
python3 orca/pstack.py bind /path/to/project/AGENTS.md
```

Pass the file your host actually loads (for example, `CLAUDE.md` for Claude Code). `bind` preserves existing content and is idempotent — running it multiple times keeps a single guard block. Hosts without automatic instruction loading rely on conversation context or their own sticky-skill feature.

---

## CLI Reference

All subcommands are exposed through `python3 orca/pstack.py <command>`:

| Command | Description |
| --- | --- |
| `build` | Materialize `orca/.runtime/` from `pstack/`, injecting `HOST.md` / `SETUP.md` overlays and `orca-` skill namespacing |
| `install <skills_dir> [--entrypoints]` | Build and symlink entry-point skills (or all 60 skills without `--entrypoints`) into `<skills_dir>` |
| `catalog [--agent <id>] [--catalog-worktree <sel>]` | List installed Orca agents or available models & supported efforts for a specific agent |
| `defaults` | Print upstream `pstack` role names, default models, and panel seat ordering as JSON |
| `show` | Print the active personal configuration (`models.json` or default `{budget: "large", roles: {}}`) |
| `configure <file> [--catalog-worktree <sel>]` | Validate a JSON config file against the live Orca catalog and atomically save it |
| `resolve <role> [options]` | Resolve a role/seat (`--seat N`, `--adjust -3..1`, `--parent-agent`, `--parent-model`, `--parent-effort`, `--parent-vendor`, `--catalog-worktree`) to concrete `{agent, model, effort}` JSON |
| `start <role> --spec-file <file> [options]` | Wrap `<file>` with worker contract + `HOST.md` + delegate profile (`--delegate poteto-agent\|comment-sicko\|generalPurpose`, `--worktree current\|new-child\|...`) and invoke `orca orchestration worker-start` |
| `mode <on\|off\|status>` | Enable, disable, or check persistent `orca-poteto-mode` state for the current session |
| `bind <instructions_file>` | Idempotently append the `orca-poteto-mode` session guard to a host instruction file |

### Environment Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `XDG_CONFIG_HOME` | `~/.config` | Base directory for `pstack-orca/` config and session markers |
| `PSTACK_ORCA_CONFIG` | `$XDG_CONFIG_HOME/pstack-orca/models.json` | Explicit config file path (useful for isolated tests) |
| `ORCA_CLI_COMMAND` | `orca` (macOS/Win) / `orca-ide` (Linux) | Orca CLI executable name or path |
| `ORCA_AGENT_SESSION_ID` (and fallbacks) | *(host-provided)* | Stable session identity for `mode on\|off\|status` |

---

## Upstream Workflows, Runtime Contract & Verification

- **Upstream Fidelity:** `build` preserves all 60 skills, 22 playbooks, 2 agent profiles, 24 principles, scripts, and assets from [`../pstack/`](../pstack/). Companion skills referenced by `pstack` (such as `deslop`, `control-ui`, and `control-cli`) are resolved from [`../cursor-team-kit/`](../cursor-team-kit/).
- **Runtime Contract:** Workspace isolation, read-only rules, cross-vendor judging, credentials, and explicit reporting of skipped Cursor-only services (cloud dashboards, Bugbot launch, Cursor automations) are governed by [HOST.md](HOST.md). Both one-shot and persistent mode share the exact same routing rules.
- **Unit Tests:**

```sh
python3 -m unittest discover -s orca -v
```

The test suite verifies runtime generation fidelity, budget calculations, parent inheritance, cross-vendor Arena judge enforcement, session isolation, idempotent `bind`, and symlink migration safety.

- **Real Acceptance Runs:** See [ACCEPTANCE.md](ACCEPTANCE.md) for the verified CLIs, actual model routes, and observed outcomes.
