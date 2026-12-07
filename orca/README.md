# pstack-orca

在任意能调用 Orca CLI 的会话中启动 `orca-poteto-mode`。当前会话负责选 playbook、决定是否派工和验收结果。角色绑定可以指向当前工作区里 Orca 支持的其他 CLI。此适配器需要 Python 3.8+（`copytree(dirs_exist_ok=True)`）和支持 `agent installed`、`agent models`、`orchestration worker-start` 的 Orca。

## 安装

在 fork 根目录运行：

```sh
python3 orca/pstack.py build
python3 orca/pstack.py install --entrypoints ~/.agents/skills
```

第二条把 `orca-poteto-mode`、`orca-setup-pstack`、`orca-poteto-help` 链接到指定的 skills 目录。Claude Code 可用 `~/.claude/skills`，Antigravity CLI 可用其 skills 目录，其他宿主传入自己的路径。去掉 `--entrypoints` 可链接全部技能。所有公开技能使用 `orca-` 前缀。重新安装会迁移指向本 checkout 的旧链接，保留原版技能和其他来源的安装。升级后在原 checkout 重跑 `build`，现有链接继续有效。要卸载，移除本次创建、且仍指向此 checkout 的技能链接。

重新打开 Orca 中的 CLI 会话。用该 CLI 的技能选择器启动 `orca-setup-pstack` 或 `orca-poteto-mode`（斜杠或其他前缀由宿主决定）。没有选择器也可以直接让主脑读取 `build` 打印的目录中的 `skills/poteto-mode/SKILL.md`。

## 选择角色和预算

在 Orca 管理的工作区运行 `orca-setup-pstack`。它读取实际安装的 agent 与模型，展示上游默认值，询问预算和需要替换的角色。预算 large、medium、small 基于每个席位自己的推理强度分别保持、降低一档、降低两档。角色可继承当前主脑，或选 agent、模型以及可选的基础强度。只选择 agent 时使用其自身配置，无法显式控制预算。已安装的 CLI 不一定有可枚举的模型。可以单独调用：

```sh
python3 orca/pstack.py catalog
python3 orca/pstack.py catalog --agent <agent-id>
python3 orca/pstack.py defaults
python3 orca/pstack.py show
python3 orca/pstack.py resolve 'bug-fix'
```

个人配置默认在 `~/.config/pstack-orca/models.json`，也支持 `XDG_CONFIG_HOME`。测试可用 `PSTACK_ORCA_CONFIG` 指定独立文件。默认预算是 large，未设置的角色继续匹配上游默认模型。缺少相应模型时通过 `orca-setup-pstack` 选定替代者。更换主脑无需修改个人配置。

## 单次与持续模式

直接调用技能只作用于当前任务。要持续启用，告诉当前主脑「本会话持续使用 orca-poteto-mode」，要退出就说「退出 orca-poteto-mode」。适配器的 `mode on|off|status` 读写当前会话自己的标记。新会话默认关闭。

要让支持固定指令文件的宿主在普通后续消息或压缩上下文后重新加载模式，可在需要的项目用 `bind` 将状态检查追加到宿主实际加载的文件，例如：

```sh
python3 orca/pstack.py bind /path/to/project/AGENTS.md
```

对使用其他入口的 CLI 传入相应文件，例如 Claude Code 的 `CLAUDE.md`。它保留已有内容，重复运行只保留一份检查。没有固定指令加载能力的宿主依靠会话上下文或自身的常驻技能功能。

## 原版工作流程与验收

`build` 从同一 checkout 的 [pstack](../pstack/) 生成本机技能树。它保留上游 60 个技能、22 套 playbook、代理角色、原则、脚本和资源，在技能入口加上 [Orca 运行说明](HOST.md)。设置技能另加针对 Orca 的模型目录与配置说明。工作区、只读、交叉评审、凭证与未覆盖的 Cursor 服务按运行说明处理。持续模式与一次性调用都使用相同的路由规则。

运行 `python3 -m unittest discover -s orca -v` 核对生成内容、预算、继承、跨厂商裁判和会话隔离。[真实验收记录](ACCEPTANCE.md)列出已运行的 CLI、实际模型路由和结果。
