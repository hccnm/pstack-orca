<div align="center">

# pstack-orca

**Run Cursor's [pstack](pstack/) rigorous engineering workflows natively across any CLI agent managed by Orca.**

[English](README.md) · [简体中文](README.zh-CN.md) · [Release notes](https://github.com/hccnm/pstack-orca/releases)

[![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Upstream pstack](https://img.shields.io/badge/upstream%20pstack-v0.15.51-black)](pstack/plugin.json)
[![Skills & Playbooks](https://img.shields.io/badge/skills-60%20%7C%2022%20playbooks-0ea5e9)](pstack/README.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-22c55e)](pstack/LICENSE)

</div>

---

## Overview

**pstack-orca** adapts [`pstack`](pstack/) — Lauren Tan's (`@poteto`) engineering workflow suite of **60 skills**, **22 playbooks**, **24 principles**, and **2 specialized subagents** — to run natively on **Orca orchestration**.

Start a task from **any CLI session** that can invoke the Orca CLI (such as **Claude Code**, **Codex**, or **Antigravity CLI**). Your current session acts as the coordinator — selecting the playbook, tracking the task list, and independently verifying results — while Orca dispatches workers across heterogeneous CLIs, models, and isolated git worktrees and returns structured `worker_done` evidence.

## Highlights

- **Cross-CLI Native Orchestration** — Dispatches workers via `orca orchestration worker-start` and collects evidence through `worker_done`, replacing Cursor-specific subagent hooks without unmanaged subshells.
- **100% Upstream Workflow Fidelity** — `orca/pstack.py build` materializes the runtime tree directly from [`pstack/`](pstack/), preserving all 60 skills (36 commands + 24 principles), 22 playbooks, agent profiles, scripts, and references verbatim.
- **Collision-Free Coexistence** — Publishes under the `pstack-orca` plugin namespace with an `orca-` prefix on all public skills (`orca-poteto-mode`, `orca-setup-pstack`, `orca-poteto-help`, `orca-automate-me`), keeping upstream `pstack` and third-party skills untouched.
- **Live Catalog, Budgets & Cross-Vendor Judging** — Discovers installed agents and models dynamically via Orca, scales reasoning effort by budget (`large` / `medium` / `small`), supports parent inheritance (`inherit-parent` / `auto`), and enforces independent cross-vendor checks for Arena judges.
- **Per-Session Persistent Mode** — Opt into multi-turn `orca-poteto-mode` strictly scoped to the current session ID, with idempotent instruction binding (`AGENTS.md`, `CLAUDE.md`, etc.) for hosts that reload project instructions.

## Architecture

```mermaid
flowchart LR
    U["User Task"] --> C["Coordinator CLI<br/>(Claude Code / Codex / Antigravity / ...)"]
    C -- "1. Match playbook & rules" --> R["orca/.runtime/<br/>Materialized pstack + HOST.md"]
    C -- "2. Resolve role & budget" --> P["orca/pstack.py<br/>catalog · resolve · start"]
    CFG["~/.config/pstack-orca/models.json"] -.-> P
    P -- "3. worker-start" --> O["Orca Native Orchestration"]
    O --> W1["Worker A (e.g. Codex)<br/>current / isolated worktree"]
    O --> W2["Worker B (e.g. Claude Code)<br/>read-only / Arena panel"]
    W1 -- "4. worker_done (evidence)" --> C
    W2 -- "4. worker_done (evidence)" --> C
    C --> V["5. Independent Verification & Acceptance"]
```

## Quick Start

### Prerequisites

- **Python 3.8+**
- **Orca CLI** supporting `agent installed`, `agent models`, and `orchestration worker-start` (Linux defaults to `orca-ide`; override via `ORCA_CLI_COMMAND`)

### 1. Install or upgrade

Install [pstack-orca from npm](https://www.npmjs.com/package/pstack-orca) using Node.js and npm. Choose the command for your host and run it again to upgrade.

```sh
# Codex (~/.agents/skills)
npx --yes pstack-orca@latest install

# Claude Code
npx --yes pstack-orca@latest install --skills-dir ~/.claude/skills
```

To pin a release, replace `@latest` with a specific version such as `@0.1.0`. Connected hosts share the selected release. The runtime lives in `$XDG_DATA_HOME/pstack-orca` (default `~/.local/share/pstack-orca`) and survives npm cache cleanup. The installer migrates valid entry links from checkout installations in the selected skills directory and preserves personal settings. Keep the old checkout until migration is complete. If you used `bind`, rebind your project instructions using the installed `current/orca/pstack.py bind`.

#### Install from source

```sh
git clone https://github.com/hccnm/pstack-orca.git
cd pstack-orca

# Materialize the Orca runtime tree under orca/.runtime/
python3 orca/pstack.py build

# Link the four entry-point skills (orca-poteto-mode, orca-setup-pstack, orca-poteto-help, orca-automate-me)
python3 orca/pstack.py install --entrypoints ~/.agents/skills
```

> [!TIP]
> Pass your host's skills directory (for example, `~/.claude/skills` for Claude Code, or your Antigravity CLI skills directory). Omit `--entrypoints` to link all 60 `orca-*` skills. Re-running `install` safely migrates older symlinks owned by this checkout without touching upstream `pstack` or third-party skills.

### 2. Configure Roles & Reasoning Budget

Open a new CLI session inside an Orca-managed workspace and invoke **`orca-setup-pstack`** (slash prefix depends on your host, e.g. `/orca-setup-pstack`).

It inspects your live Orca agent/model catalog, compares against upstream defaults, lets you pick a reasoning budget (**`large`** / **`medium`** / **`small`**) and per-role bindings, and atomically writes your personal config to `~/.config/pstack-orca/models.json`.

### 3. Run Rigorous Workflows

Invoke **`orca-poteto-mode`** on any non-trivial task:

```text
/orca-poteto-mode Reproduce the intermittent scroll drift bug first, trace the root cause, fix it, and verify with a test.
```

- **One-shot (default):** applies only to the current task.
- **Persistent session mode:** tell the coordinator *"keep `orca-poteto-mode` active for this session"* (runs `mode on` scoped to this session only) and *"exit `orca-poteto-mode`"* when done.
- **Reload across context compaction:** run `python3 orca/pstack.py bind /path/to/project/AGENTS.md` (or `CLAUDE.md`) to append an idempotent session guard.

Need help picking a skill or playbook? Invoke **`orca-poteto-help`**.

## Host Skill Directories

| Host / CLI | Typical Skills Directory | Session Guard File (`bind`) |
| --- | --- | --- |
| Shared / Orca default | `~/.agents/skills` | `AGENTS.md` |
| Claude Code | `~/.claude/skills` | `CLAUDE.md` |
| Codex | `~/.agents/skills` (or host skills path) | `AGENTS.md` |
| Antigravity CLI | Host skills directory | `AGENTS.md` |
| Any CLI without skill picker | Read `orca/.runtime/skills/poteto-mode/SKILL.md` directly | — |

## Verified Cross-CLI Runs

Real end-to-end acceptance runs were verified on macOS with Orca `1.4.290` against upstream baseline `cursor/plugins@a19705b938ad`:

| Coordinator | Dispatched Worker | Verified Scenario |
| --- | --- | --- |
| Claude Code (DeepSeek gateway route) | Codex (`gpt-6-luna`) | Repro-first bug fix with independent coordinator test re-run |
| Codex (`gpt-6-luna`) | Claude Code (DeepSeek route) | Read-only investigation with exact line/value verification & zero diff |
| Antigravity (`gemini-4-hydrogen`, `low`) | Codex (`gpt-6-luna`) | Structured `--body-file` evidence reporting & independent re-read |

See [orca/ACCEPTANCE.md](orca/ACCEPTANCE.md) for the complete verification log (including budget conversion, per-session mode isolation, and merge-boundary checks).

## Documentation

| Document | Purpose |
| --- | --- |
| [orca/README.md](orca/README.md) ([中文](orca/README.zh-CN.md)) | Full installation, model configuration, persistent mode, and CLI reference |
| [orca/HOST.md](orca/HOST.md) | Runtime binding contract read by coordinators and dispatched workers |
| [orca/SETUP.md](orca/SETUP.md) | Orca-specific setup procedure embedded into `orca-setup-pstack` |
| [orca/ACCEPTANCE.md](orca/ACCEPTANCE.md) | Real multi-CLI acceptance test records and coverage notes |
| [pstack/README.md](pstack/README.md) | Upstream `pstack` philosophy, full skill list, 22 playbooks, and 24 principles |

## Repository Structure

This repository is a fork of [`cursor/plugins`](https://github.com/cursor/plugins) (baseline `a19705b938ad`) with the Orca adapter isolated under `orca/` so upstream `pstack/` stays unmodified and easy to sync:

```text
pstack-orca/
├── orca/                  # Orca runtime adapter (build, install, catalog, resolve, start, mode, bind)
│   ├── pstack.py          # Zero-dependency Python CLI
│   ├── HOST.md            # Orca runtime binding contract
│   ├── SETUP.md           # Setup workflow overlay for Orca catalogs
│   ├── README.md          # Detailed operations & CLI reference (EN / ZH)
│   ├── ACCEPTANCE.md      # Multi-CLI acceptance records
│   ├── test_pstack.py     # Unit test suite
│   └── .runtime/          # Generated materialized skill tree (gitignored)
├── pstack/                # Unmodified upstream pstack source (60 skills, 22 playbooks, 2 agents)
├── cursor-team-kit/       # Upstream companion skills referenced by pstack (deslop, control-ui, control-cli)
└── scripts/               # Upstream plugin & pstack documentation validators
```

## Testing & Verification

```sh
# Run the Orca adapter unit test suite
python3 -m unittest discover -s orca -v

# Verify upstream pstack documentation integrity
node scripts/check-pstack-docs.mjs
```

## Credits & License

- **Upstream `pstack`** is created by [Lauren Tan (`@poteto`)](https://x.com/poteto) in [`cursor/plugins`](https://github.com/cursor/plugins).
- Licensed under the [MIT License](pstack/LICENSE).
