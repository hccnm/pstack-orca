# pstack-orca 操作与 CLI 参考手册

[English](README.md) · [简体中文](README.zh-CN.md) · [返回项目主页](../README.zh-CN.md)

在任意能调用 Orca CLI 的会话中启动 `orca-poteto-mode`。当前会话作为主脑负责选择 playbook、决定是否派工和独立验收结果；各角色绑定可指向当前工作区里 Orca 支持的其他 CLI。

---

## 环境要求

- **Python 3.8+**（依赖 `shutil.copytree(..., dirs_exist_ok=True)`）
- 支持 `agent installed`、`agent models`、`orchestration worker-start` 的 **Orca CLI**
  - macOS / Windows 默认调用 `orca`，Linux 默认调用 `orca-ide`
  - 可通过环境变量 `ORCA_CLI_COMMAND` 覆盖可执行文件名或路径

---

## 安装、升级与卸载

### 通过 npm 安装或升级

在装有 Node.js 和 npm 的机器上运行：

```sh
npx --yes pstack-orca@latest install
```

默认技能目录为 `~/.agents/skills`。Claude Code 用户在命令末尾加 `--skills-dir ~/.claude/skills`。升级时重复执行同一条命令。

### 从源码构建与安装

在仓库根目录运行：

```sh
python3 orca/pstack.py build
python3 orca/pstack.py install --entrypoints ~/.agents/skills
```

- `build` 从同一 checkout 的 [`../pstack/`](../pstack/) 生成本机运行时技能树 `orca/.runtime/`，并打印生成路径。
- `install --entrypoints <skills-dir>` 将 4 个入口技能 — **`orca-poteto-mode`**、**`orca-setup-pstack`**、**`orca-poteto-help`**、**`orca-automate-me`** — 软链接到指定的 skills 目录：
  - Claude Code：`~/.claude/skills`
  - Antigravity CLI：宿主对应的 skills 目录
  - 通用 / 其他宿主：`~/.agents/skills` 或宿主自己的路径
- 去掉 `--entrypoints` 可链接全部 60 个 `orca-*` 技能。
- 所有公开技能均归属 `pstack-orca` 插件并使用 `orca-` 前缀。重复执行 `install` 会自动迁移指向本 checkout 的旧链接，同时完整保留原版 `pstack` 和其他来源的安装。

在想提炼工作习惯的 Orca 工作区运行 `/orca-automate-me`。它读取该工作区可访问的会话和已索引的对话片段，再请你确认要保留哪些习惯。

### 在 CLI 中启动

重新打开 Orca 中的 CLI 会话，通过该 CLI 的技能选择器启动 `orca-setup-pstack` 或 `orca-poteto-mode`（斜杠或其他前缀由宿主决定）。

如果宿主没有技能选择器，可以直接让主脑读取 `build` 打印目录中的：

```text
<build-打印路径>/skills/poteto-mode/SKILL.md
```

### 从源码升级

在原 checkout 拉取最新代码后重新运行 `build`：

```sh
python3 orca/pstack.py build
```

已有软链接继续有效；上游删除或重命名的过期产物会在 `build` 时自动清理。

### 卸载

删除 skills 目录中本次创建且仍指向当前 checkout（`orca/.runtime/skills/`）的 `orca-*` 软链接即可。个人配置独立保存在 `~/.config/pstack-orca/`。

---

## 角色、预算与模型配置

在 Orca 管理的工作区运行 **`orca-setup-pstack`**。它会读取实际安装的 agent 与模型，展示上游默认值，询问预算和需要替换的角色，经实时目录校验后原子写入个人配置。

### 推理预算（Budget）

预算以每个席位自身的基础推理强度为基准，沿 4 档阶梯（`low` ← `medium` ← `high` ← `xhigh`）相对降档：

| 预算档位 | 强度偏移 | 示例（基准 `xhigh`） | 示例（基准 `high`） |
| --- | --- | --- | --- |
| `large`（默认） | `0`（保持） | `xhigh` | `high` |
| `medium` | `-1` 档 | `high` | `medium` |
| `small` | `-2` 档 | `medium` | `low` |

- 未配置的角色继续匹配上游默认模型；若目录中缺少该模型，请通过 `orca-setup-pstack` 选定替代者。
- 切换主脑 CLI 无需修改个人配置。

### 席位写法

每个角色对应一个席位列表（单角色槽位仅含 1 项；评审团角色 `arena runners`、`arena cross-judge pool`、`interrogate reviewers` 为有序多项列表）：

| 席位格式 | 说明 |
| --- | --- |
| `{"agent": "<id>", "model": "<model-id>", "effort": "<base>"}` | 显式指定 agent、模型及可选基础强度（`low` / `medium` / `high` / `xhigh`），受预算缩放 |
| `{"agent": "codex", "model": "gpt-6.3-astra", "effort": "persistent"}` | 长任务模式仅限 `codex` 席位，且 `catalog --agent codex` 必须为该模型列出 `persistent`。预算和派工强度调整均不影响此模式。 |
| `{"agent": "<id>"}` | 仅指定 agent，使用该 CLI 自身默认配置（适用于无枚举模型列表的 CLI；无法显式控制预算） |
| `"inherit-parent"` 或 `"auto"` | 继承当前主脑的实际 agent 与模型（不可用作 `arena cross-judge pool` 裁判） |
| `{"agent": "<id>", "model": "<route>", "vendor": "<vendor>"}` | 为网关路由显式声明 `vendor`，供 Arena 独立跨厂商裁判校验（`gemini-` / `gpt-` / `claude-` / `deepseek-` 前缀自动识别） |

### 配置文件（`models.json`）

- 默认路径：`~/.config/pstack-orca/models.json`
- 支持 `XDG_CONFIG_HOME`（`$XDG_CONFIG_HOME/pstack-orca/models.json`）
- 测试或隔离场景可通过 `PSTACK_ORCA_CONFIG` 指定独立文件

`models.json` 示例：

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

也可以直接通过命令行查询目录与解析结果：

```sh
python3 orca/pstack.py catalog
python3 orca/pstack.py catalog --agent <agent-id>
python3 orca/pstack.py defaults
python3 orca/pstack.py show
python3 orca/pstack.py resolve 'bug-fix'
```

---

## 单次模式与持续模式

### 单次模式（默认）

直接调用 `orca-poteto-mode` 只作用于当前任务。每个新会话默认关闭持续模式。

### 会话级持续模式

- **开启**：告诉当前主脑「本会话持续使用 `orca-poteto-mode`」（触发 `python3 orca/pstack.py mode on`）。
- **退出**：告诉当前主脑「退出 `orca-poteto-mode`」（触发 `python3 orca/pstack.py mode off`）。

状态标记按会话 ID 哈希隔离保存在 `~/.config/pstack-orca/sessions/<sha256(session-id)>`（按优先级读取 `ORCA_AGENT_SESSION_ID`、`ANTIGRAVITY_CONVERSATION_ID`、`CODEX_THREAD_ID`、`CLAUDE_SESSION_ID`、`PSTACK_ORCA_SESSION_ID`），绝不影响其他会话。

### 上下文压缩后自动恢复（`bind`）

要让支持固定指令文件的宿主在普通后续消息或压缩上下文后自动重新加载模式，可在目标项目运行 `bind` 将状态检查追加到宿主实际加载的文件中：

```sh
python3 orca/pstack.py bind /path/to/project/AGENTS.md
```

对使用其他入口的 CLI 传入对应文件（例如 Claude Code 传入 `CLAUDE.md`）。`bind` 会保留原有内容且具备幂等性，重复运行只保留一份守卫块。没有固定指令加载能力的宿主依靠会话上下文或自身的常驻技能能力。

---

## CLI 子命令速查

所有子命令均通过 `python3 orca/pstack.py <command>` 调用：

| 子命令 | 说明 |
| --- | --- |
| `build` | 从 `pstack/` 生成 `orca/.runtime/`，注入 `HOST.md` / `SETUP.md` 覆盖与 `orca-` 命名空间 |
| `install <skills_dir> [--entrypoints]` | 构建并将入口技能（去掉 `--entrypoints` 为全部 60 个技能）软链接到 `<skills_dir>` |
| `catalog [--agent <id>] [--catalog-worktree <sel>]` | 列出当前工作区已安装的 Orca agent，或指定 agent 的可用模型与推理档位 |
| `defaults` | 以 JSON 打印上游 `pstack` 角色名、默认模型及评审团席位顺序 |
| `show` | 打印当前生效的个人配置（`models.json` 或默认值 `{budget: "large", roles: {}}`） |
| `configure <file> [--catalog-worktree <sel>]` | 按实时 Orca 目录校验配置 JSON 并原子保存 |
| `resolve <role> [options]` | 解析指定角色与席位（`--seat N`、`--adjust -3..1`、`--parent-agent`、`--parent-model`、`--parent-effort`、`--parent-vendor`、`--catalog-worktree`），输出具体 `{agent, model, effort}` |
| `start <role> --spec-file <file> [options]` | 为 `<file>` 注入 worker 契约、`HOST.md` 与代理角色（`--delegate poteto-agent\|comment-sicko\|generalPurpose`、`--worktree current\|new-child\|...`），调用 `orca orchestration worker-start` 派工 |
| `mode <on\|off\|status>` | 开启、关闭或查询当前会话的 `orca-poteto-mode` 持续状态 |
| `bind <instructions_file>` | 幂等追加 `orca-poteto-mode` 会话守卫到宿主项目指令文件 |

### 环境变量

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `XDG_CONFIG_HOME` | `~/.config` | `pstack-orca/` 配置与会话标记的基础目录 |
| `PSTACK_ORCA_CONFIG` | `$XDG_CONFIG_HOME/pstack-orca/models.json` | 显式指定配置文件路径（常用于独立测试） |
| `ORCA_CLI_COMMAND` | `orca`（macOS/Win）/ `orca-ide`（Linux） | Orca CLI 可执行文件名或路径 |
| `ORCA_AGENT_SESSION_ID`（及回退变量） | *（宿主注入）* | 用于 `mode on\|off\|status` 的稳定会话标识 |

---

## 原版工作流、运行规范与验收

- **完整保留上游内容**：`build` 保留 [`../pstack/`](../pstack/) 的全部 60 个技能、22 套 playbook、2 个代理角色、24 条原则、脚本与资源；上游跨插件引用的配套技能（如 `deslop`、`control-ui`、`control-cli`）直接从同仓库的 [`../cursor-team-kit/`](../cursor-team-kit/) 解析。
- **运行规范**：工作区隔离、只读限制、跨厂商评审、凭证边界以及未覆盖的 Cursor 专有服务（云端仪表板、Bugbot 启动、Cursor 自动化）均按 [HOST.md](HOST.md) 处理。持续模式与单次调用共用完全一致的路由规则。
- **单元测试**：

```sh
python3 -m unittest discover -s orca -v
```

覆盖生成内容一致性、预算换算、父级继承、跨厂商裁判校验、会话隔离、幂等 `bind` 与旧链接迁移保护。

- **真实验收记录**：见 [ACCEPTANCE.md](ACCEPTANCE.md)，包含已实测的 CLI、模型路由与可复核结果。

## 发布 npm 版本和 GitHub Release

维护者在适配改动合入后更新根目录 `package.json` 的版本。首次使用此工作流发布前，在 npm 为 `pstack-orca` 配置 GitHub Actions trusted publisher，绑定 `hccnm/pstack-orca` 和 `publish-npm.yml`。推送与包版本对应的标签（例如 `npm-v0.1.0`）会触发工作流。CI 运行适配器测试，在临时用户目录验证实际 tarball 的安装、迁移、升级和回退，然后通过 OIDC 发布同一份 tarball。

打标签前，在 `.github/releases/<版本号>.md` 写明用户能感受到的变化、启用方式和升级影响。首行使用 `# 标题`，正文从第二行开始，可参考 [0.2.0](../.github/releases/0.2.0.md)。工作流自动附上指定版本的安装命令、npm 链接和版本对比。缺少说明文件时使用上个 npm 标签以来的主线提交摘要。

npm 发布成功且公共目录可见后，工作流会沿用同一标签创建 [GitHub Release](https://github.com/hccnm/pstack-orca/releases)。如果只需补发说明，在 Actions 的 **GitHub Release** 工作流中选择 `main` 并输入已有标签，例如 `npm-v0.2.0`。该操作跳过已有 Release，不会重新发布 npm 包。

本地验证可以运行：

```sh
out=$(mktemp -d)
pkg=$(npm pack --silent --pack-destination "$out")
bash scripts/test-npm-install.sh "$out/$pkg"
```
