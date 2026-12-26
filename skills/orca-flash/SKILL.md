---
name: orca-flash
description: 在 Orca 本机终端由 Codex 的 GPT 主会话规划和验收，通过 Orca 把复杂任务中的独立实现、调研、批处理或测试交给 OpenCode Go 的 DeepSeek Flash 1214。适用于“体系一”“交给 Flash”等要求。普通问答、只用 GPT、非 GPT 会话和已派发的 Worker 跳过。
---

# GPT 规划，Flash 执行

仅用于本机 Orca 终端内的 GPT 主会话。用户指定其他方式时以用户为准。读共享的 `orchestration` 技能，按其版本指南处理派发和回信。收到带 Task 和 Dispatch 标识的任务时按 Worker 身份执行，禁止递归派发。

1. GPT 先明确目标、关键决策与验收条件。默认合并成一个能独立完成的任务。给出工作区内的相对路径、可读写范围、不得触碰的文件、测试方法和交付物。只传必要信息，密钥、私人记录和禁止外发的材料不交给第三方模型。无需派发的部分由 GPT 处理。
2. 从目标 Orca 工作区运行下方命令，替换任务内容。多行任务可用 `--spec-file <文件路径>`。脚本检查当前工作区、OmO 和模型后调用官方 worker-start，固定 `opencode` 及 `opencode-go/deepseek-v4.1-flash`。只检查时用 `--check`。

```sh
python3 "${CODEX_HOME:-$HOME/.codex}/skills/orca-flash/scripts/dispatch.py" --spec '给 src/parser.py 增加边界测试。只改 tests/test_parser.py，运行对应测试，报告结果与未覆盖项。'
```

3. 默认左侧 Codex，右侧 Flash，完成后保留。只复用本次 Codex 会话创建的空闲专用窗格，复用会延续上下文。需要隔离的无关任务或用户要求独立窗口时加 `--tab`，现有分屏不适用时脚本也会改用新标签页。不要接管用户自行打开的 OpenCode。首次使用新窗格时模型由该进程的独立配置指定，Orca 接管已有终端时回执可能没有 model 字段。
4. 核对回执，说明任务实际位于右侧还是独立标签页。已派发时按 Orca 的 next 指示结束当前轮次，保持文件不冲突，等待自动唤醒。禁止轮询、索要例行进度或另开 GPT 子代理跟进。派发失败按官方恢复指引处理，状态不明时先核对原任务，不能重复启动或悄悄换模型。被 OmO 检查拦截时保留用户的独立环境并说明原因。
5. 唤醒后按通知读取消息。只在影响范围、权限或方案时请用户决定。GPT 对照原验收条件核查关键差异和测试证据，有缺口再针对性验证。需要返工时通过 `orchestration send --to dispatch:<原编号>` 继续同一任务。最终向用户简报结果、验证和遗留问题。
