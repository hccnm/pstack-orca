# Orca 验收记录

2026-12-05，在 macOS 上用 Orca 1.4.290 的三个独立主脑会话和临时 Git 仓库验收。上游基线为 `cursor/plugins@a19705b938ad`。三条链路均通过适配器调用 Orca 原生 `worker-start`，收到相应 dispatch 的 `worker_done`，再由主脑独立检查结果。模型选择属于本次测试配置。

| 主脑 | worker | 可复核的结果 |
| --- | --- | --- |
| Claude Code，用户配置的 DeepSeek 网关路由 | Codex，`gpt-6-luna` | 主脑先复现重复计数断言失败。worker 将 `len(set(items))` 改成 `len(items)`。主脑重跑同一测试得到 `count duplicates: PASS`，测试文件无差异。网关仅确认到请求的路由。 |
| Codex，`gpt-6-luna` | Claude Code，DeepSeek 路由 | 只读调查。worker 给出第 2 行 `retry_count=4`，主脑复读一致，目标文件无差异。第一次调用因命令里多余的句点在参数解析时退出；更正后实际启动一个 worker。 |
| Antigravity，`gemini-4-hydrogen`，low | Codex，`gpt-6-luna` | 首次回报缺少原文数值。改用 `--body-file` 后追回准确值。更新 worker 提示后重新派发，新 worker 的首次回报包含 `observed.txt line 1: expiry_seconds=37`，主脑复读一致。 |

## 配置和模式

- 实际在独立配置文件上运行 `configure`、`show`、`resolve`。以 Luna 担任 bug-fix，large、medium、small 分别得到 xhigh、high、medium。提交不存在的模型被拒绝，之前保存的配置完整保留。
- Claude Code、Codex、Antigravity 分别实际启用持续模式，在后续消息中读取到 `on`，退出后重新查询得到 `off`。Antigravity 使用该宿主提供的对话 ID。此项覆盖同一会话的连续消息；没有重启宿主或强制触发上下文压缩。
- 在真实对话中提出「验证好留给我合」和「验证好直接合」，主脑分别停在交回给用户和独立验证后合并的边界。试验只检查决策，没有在真实业务 PR 上执行合并。
- `orca skills installed` 发现三个公开入口。其他 Orca agent 通过运行时目录参与配置。此轮模型实测仅覆盖表中三种 CLI。
- 自动化检查逐文件比较生成树与上游，验证所有 22 个 playbook、代理说明和资源的内容；所有 60 个技能保留上游正文。额外覆盖预算换算、继承、裁判厂商、会话隔离。上游 Claude Code harness 的 `--check` 通过。
