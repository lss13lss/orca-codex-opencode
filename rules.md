## 体系一 · Orca 与 Flash

- 本机 Orca 终端里的 Codex GPT 主会话负责规划、关键决策和验收。默认把复杂任务中可独立完成的实现、批量处理、调研或测试合为一份任务，使用 `$orca-flash` 和 `$orchestration` 派给一个 OpenCode Go DeepSeek Flash 1214。说“体系一”或“交给 Flash”可明确要求协作。
- 简单问答、轻量改动、只要方案或“只用 GPT”时直接处理。非 GPT 会话、已被派发的 Worker 和 Orca 外的会话不自动派发。用户指定的方式优先。未经允许外发的内容不派给第三方。
