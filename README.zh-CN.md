<div align="center">

# pstack-orca

**在 Orca 管理的任意 CLI 代理中原生运行 Cursor [pstack](pstack/) 严谨工程工作流。**

[English](README.md) · [简体中文](README.zh-CN.md) · [版本更新](https://github.com/hccnm/pstack-orca/releases)

[![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Upstream pstack](https://img.shields.io/badge/upstream%20pstack-v0.15.51-black)](pstack/plugin.json)
[![Skills & Playbooks](https://img.shields.io/badge/skills-60%20%7C%2022%20playbooks-0ea5e9)](pstack/README.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-22c55e)](pstack/LICENSE)

</div>

---

## 项目简介

**pstack-orca** 是 [`pstack`](pstack/)（Lauren Tan / `@poteto` 开源的高质量工程工作流套件，包含 **60 个技能**、**22 套 playbook**、**24 条工程原则**与 **2 个专用代理角色**）的 **Orca 原生编排适配器**。

你可以在任意能调用 Orca CLI 的会话中发起任务（例如 **Claude Code**、**Codex**、**Antigravity CLI** 等）。当前会话作为主脑负责选择 playbook、维护任务清单与独立验收，并由 Orca 原生编排跨不同 CLI、模型与隔离 Git worktree 派发 worker，最终通过 `worker_done` 回收可验证的真实证据。

## 核心特性

- **跨 CLI 原生编排** — 通过 `orca orchestration worker-start` 派发任务并用 `worker_done` 回收结果，替代 Cursor 专有子代理机制，避免无管控的后台子进程。
- **完整保留上游工作流** — `orca/pstack.py build` 直接基于同仓库的 [`pstack/`](pstack/) 生成运行时技能树，原样保留全部 60 个技能（36 个命令技能 + 24 条工程原则）、22 套 playbook、代理配置、脚本与参考文档。
- **独立命名空间共存** — 生成插件名为 `pstack-orca`，所有公开技能统一使用 `orca-` 前缀（入口为 `orca-poteto-mode`、`orca-setup-pstack`、`orca-poteto-help`、`orca-automate-me`），与原版 `pstack` 及其他来源的技能和平共存、互不覆盖。
- **动态模型目录、预算换算与跨厂商裁判** — 从 Orca 实时读取已安装的 agent 与模型目录；支持 `large` / `medium` / `small` 三档推理预算按席位相对降档；支持继承当前主脑（`inherit-parent` / `auto`）以及 Arena 独立跨厂商裁判校验。
- **会话级持续模式** — 支持在当前会话内持续开启或退出 `orca-poteto-mode`，按会话 ID 严格隔离；提供幂等的 `bind` 命令，可将状态检查注入 `AGENTS.md` / `CLAUDE.md` 等项目指令文件。

## 架构概览

```mermaid
flowchart LR
    U["用户任务"] --> C["主脑 CLI<br/>(Claude Code / Codex / Antigravity / ...)"]
    C -- "1. 匹配 playbook 与原则" --> R["orca/.runtime/<br/>生成的 pstack + HOST.md"]
    C -- "2. 解析角色与预算" --> P["orca/pstack.py<br/>catalog · resolve · start"]
    CFG["~/.config/pstack-orca/models.json"] -.-> P
    P -- "3. worker-start" --> O["Orca 原生编排"]
    O --> W1["Worker A（如 Codex）<br/>当前 / 隔离 worktree"]
    O --> W2["Worker B（如 Claude Code）<br/>只读调查 / Arena 评审席位"]
    W1 -- "4. worker_done（实证报告）" --> C
    W2 -- "4. worker_done（实证报告）" --> C
    C --> V["5. 主脑独立验证与验收"]
```

## 快速开始

### 环境要求

- **Python 3.8+**
- 支持 `agent installed`、`agent models`、`orchestration worker-start` 的 **Orca CLI**（Linux 默认调用 `orca-ide`，可通过 `ORCA_CLI_COMMAND` 覆盖）

### 1. 安装或升级

从 [npm 安装 pstack-orca](https://www.npmjs.com/package/pstack-orca) 需要 Node.js 和 npm。按宿主选择一条命令，首次安装和后续升级都使用同一条命令。

```sh
# Codex (~/.agents/skills)
npx --yes pstack-orca@latest install

# Claude Code 用户使用其技能目录
npx --yes pstack-orca@latest install --skills-dir ~/.claude/skills
```

需要固定版本时，将 `@latest` 换成具体版本，例如 `@0.1.0`。所有已接入的宿主共享当前版本。运行时保存在 `$XDG_DATA_HOME/pstack-orca`（默认 `~/.local/share/pstack-orca`），清理 npm 缓存后仍可使用。安装器会接管所选目录中指向现有 pstack-orca checkout 的有效入口链接，并沿用个人模型配置。首次迁移前请保留旧 checkout。若项目指令文件曾运行过 `bind`，请使用新安装的 `current/orca/pstack.py bind` 重新绑定。

#### 从源码安装

```sh
git clone https://github.com/hccnm/pstack-orca.git
cd pstack-orca

# 基于上游 pstack/ 生成 Orca 运行时目录（orca/.runtime/）
python3 orca/pstack.py build

# 将 4 个入口技能（orca-poteto-mode、orca-setup-pstack、orca-poteto-help、orca-automate-me）链接到 skills 目录
python3 orca/pstack.py install --entrypoints ~/.agents/skills
```

> [!TIP]
> 按宿主实际路径传入 skills 目录（例如 Claude Code 使用 `~/.claude/skills`，Antigravity CLI 传入其对应 skills 目录）。去掉 `--entrypoints` 可链接全部 60 个 `orca-*` 技能。重复运行 `install` 会自动迁移指向本 checkout 的旧链接，同时完整保留原版技能和其他来源的安装。

### 2. 配置角色模型与推理预算

在 Orca 管理的工作区重新打开 CLI 会话，启动 **`orca-setup-pstack`**（斜杠或其他前缀依宿主而定，例如 `/orca-setup-pstack`）。

它会读取当前工作区实际安装的 agent 和模型列表，展示上游默认配置，引导你选择推理预算（**`large`** / **`medium`** / **`small`**）与各角色绑定，并将个人配置原子写入 `~/.config/pstack-orca/models.json`。

### 3. 启动严谨工程模式

在任意需要高可靠性的任务前调用 **`orca-poteto-mode`**：

```text
/orca-poteto-mode 先复现这个偶发的滚动漂移问题，定位根因后修复，并用测试证明修复有效。
```

- **单次模式（默认）**：仅对当前这一条任务生效。
- **持续模式**：对当前主脑说「本会话持续使用 `orca-poteto-mode`」（仅标记当前会话），结束时说「退出 `orca-poteto-mode`」。
- **跨上下文压缩保持状态**：对支持固定指令加载的宿主，可运行 `python3 orca/pstack.py bind /path/to/project/AGENTS.md`（Claude Code 传入 `CLAUDE.md`），幂等追加会话状态守卫。

不确定该用哪个技能或 playbook？直接调用 **`orca-poteto-help`**。

## 常见宿主目录对照

| 宿主 / CLI | 常见 Skills 目录 | 固定指令文件（`bind`） |
| --- | --- | --- |
| 通用 / Orca 默认 | `~/.agents/skills` | `AGENTS.md` |
| Claude Code | `~/.claude/skills` | `CLAUDE.md` |
| Codex | `~/.agents/skills`（或宿主配置路径） | `AGENTS.md` |
| Antigravity CLI | 宿主对应 skills 目录 | `AGENTS.md` |
| 无技能选择器的 CLI | 直接让主脑读取 `orca/.runtime/skills/poteto-mode/SKILL.md` | — |

## 实测跨 CLI 验收矩阵

以下链路已在 macOS + Orca `1.4.290` 环境下基于上游基线 `cursor/plugins@a19705b938ad` 完成真实端到端验收：

| 主脑（Coordinator） | 派发 Worker | 已验收场景 |
| --- | --- | --- |
| Claude Code（DeepSeek 网关路由） | Codex（`gpt-6-luna`） | 先复现失败断言、派工修复、主脑独立重跑测试通过 |
| Codex（`gpt-6-luna`） | Claude Code（DeepSeek 路由） | 只读调查、精确行号与配置值复核、目标文件零改动 |
| Antigravity（`gemini-4-hydrogen`, `low`） | Codex（`gpt-6-luna`） | 通过 `--body-file` 精确回报原始证据并由主脑独立复读 |

完整验收记录（含预算换算、会话隔离、合并边界确认）见 [orca/ACCEPTANCE.md](orca/ACCEPTANCE.md)。

## 文档导航

| 文档 | 说明 |
| --- | --- |
| [orca/README.zh-CN.md](orca/README.zh-CN.md) ([English](orca/README.md)) | 完整安装、模型配置、持续模式与 CLI 参数参考手册 |
| [orca/HOST.md](orca/HOST.md) | 主脑与 worker 遵循的 Orca 运行时绑定规范 |
| [orca/SETUP.md](orca/SETUP.md) | 嵌入 `orca-setup-pstack` 的 Orca 目录与配置流程 |
| [orca/ACCEPTANCE.md](orca/ACCEPTANCE.md) | 跨 CLI 端到端真实验收记录 |
| [pstack/README.md](pstack/README.md) | 上游 `pstack` 设计理念、60 技能清单、22 套 playbook 与 24 条原则 |

## 仓库结构

本仓库 fork 自 [`cursor/plugins`](https://github.com/cursor/plugins)（上游基线 `a19705b938ad`）。Orca 适配层完全收敛在 `orca/` 目录内，上游 `pstack/` 保持原样，便于后续低冲突同步上游更新：

```text
pstack-orca/
├── orca/                  # Orca 原生适配器（build / install / catalog / resolve / start / mode / bind）
│   ├── pstack.py          # 零外部依赖的 Python CLI
│   ├── HOST.md            # Orca 运行时绑定契约
│   ├── SETUP.md           # 针对 Orca 模型目录的配置引导
│   ├── README.md          # 详细操作与 CLI 参考手册（EN / ZH）
│   ├── ACCEPTANCE.md      # 多 CLI 真实验收记录
│   ├── test_pstack.py     # 单元测试套件
│   └── .runtime/          # build 生成的本机运行时技能树（已被 .gitignore 忽略）
├── pstack/                # 未改动的上游 pstack 源码（60 技能、22 playbook、2 代理）
├── cursor-team-kit/       # pstack 引用的上游配套技能（deslop / control-ui / control-cli）
└── scripts/               # 上游插件与 pstack 文档一致性校验脚本
```

## 测试与验证

```sh
# 运行 Orca 适配器单元测试
python3 -m unittest discover -s orca -v

# 校验上游 pstack 文档与技能树一致性
node scripts/check-pstack-docs.mjs
```

## 致谢与许可

- 上游 **`pstack`** 由 [Lauren Tan (`@poteto`)](https://x.com/poteto) 在 [`cursor/plugins`](https://github.com/cursor/plugins) 中创建。
- 本项目采用 [MIT License](pstack/LICENSE) 开源许可。
