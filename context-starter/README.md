# 个人上下文笔记库 · context-starter

一套可直接初始化的个人上下文库空模板：让 Codex、OpenCode 或其他能读 `AGENTS.md` 的 Agent 在会话里按需加载你确认过的背景、偏好和当前目标，并用 Daily 文档沉淀任务过程。**不包含任何真实个人资料**，所有文件都是空模板。

## 包含什么

```text
context-starter/
├── init_context.py            # 初始化 / 接入客户端 / 检查
├── README.md
└── vault/                     # 复制到目标目录的空模板库
    ├── AGENTS.md              # 项目级入口，指向 BOOTSTRAP
    ├── 00-首页.md
    ├── 00-使用规则.md
    ├── 01-日志/ 02-主题/ 03-项目/ 04-读书/
    ├── 05-成长/对话成长/
    │   ├── 个人画像/USER.md、COMMUNICATION.md
    │   ├── 会话记录/OBSERVATIONS.md
    │   └── 上下文系统/
    │       ├── BOOTSTRAP.md    # Agent 共享入口
    │       ├── CARD.md         # 常驻卡片（简要身份、入口）
    │       ├── CURRENT.md      # 当前目标
    │       └── daily/          # Daily 沉淀：模板、索引、说明
    ├── 07-模板/                # 日志、主题、项目、读书、成长模板
    ├── tools/
    │   ├── read_context.py     # 输出常驻卡片 + 沟通约定
    │   └── daily.py            # 新建 Daily 并维护索引 / 检查一致性
    └── skills/daily-sediment/SKILL.md   # Daily 沉淀 Skill
```

## 快速开始

```bash
git clone https://github.com/lss13lss/orca-codex-opencode.git
cd orca-codex-opencode

python3 context-starter/init_context.py install \
  --target ~/my-context --name "你的名字" \
  --timezone Asia/Shanghai --attach codex,opencode

python3 context-starter/init_context.py doctor --target ~/my-context
```

- `install` 把 `vault/` 复制到 `--target`（必须为空或不存在），替换 `{{NAME}}`、`{{DATE}}`、`{{TIMEZONE}}`、`{{LANGUAGE}}`、`{{VAULT_PATH}}` 等占位符；`--dry-run` 只预览。目标目录不能是非空目录，避免覆盖已有笔记。
- `--attach codex,opencode` 会把入口写入 `~/.codex/AGENTS.md` 和 `~/.config/opencode/AGENTS.md` 的托管区块（`<!-- context-starter:begin -->` … `<!-- context-starter:end -->`），并把 `daily-sediment` Skill 复制到 `~/.agents/skills/daily-sediment/SKILL.md`。修改前的原文件备份在 `~/.context-starter/backups/`。不需要自动写入时省略 `--attach`，之后随时可以单独运行 `attach`。
- 不接入全局也可以直接用：用 Obsidian 打开目标目录，或让 Agent 在该目录工作；目录自带的 `AGENTS.md` 会指向 `BOOTSTRAP`。
- `attach` 可重复执行，已是最新时不改动；更新入口路径或移动库后重跑即可。
- OpenCode 读取全局 `~/.config/opencode/AGENTS.md`；如设置了 `OPENCODE_CONFIG_DIR` 会优先用它。Codex 使用 `CODEX_HOME`（默认 `~/.codex`）。

## 初始化后先做三件事

1. 打开 `05-成长/对话成长/个人画像/USER.md` 和 `COMMUNICATION.md`，只填写「已确认」部分里你真实认可的内容。
2. 打开 `05-成长/对话成长/上下文系统/CURRENT.md`，写 1–2 条当前目标和下一步。
3. 验证默认加载：`python3 ~/my-context/tools/read_context.py`。新会话里 Agent 会读取 `BOOTSTRAP.md` 并按需查 `USER` / `CURRENT` / Daily 等。

## Daily 沉淀怎么用

- 直接对 Agent 说「**把这轮沉淀一下**」或「记到 Daily」；完成一项有复用价值的任务时，Agent 也会按 Skill 判断是否沉淀。
- 检索过去任务细节时，Agent 先读 `05-成长/对话成长/上下文系统/daily/INDEX.md`，再只打开命中的 Daily 文档。
- 手动新建：`python3 ~/my-context/tools/daily.py new --title "主题" --category "工作与项目" --summary "一句话摘要"`；检查索引一致性：`python3 ~/my-context/tools/daily.py check`。
- 边界：Daily 存任务级结论和细节；成熟判断再整理到 `02-主题/` 或 `03-项目/`；`01-日志/` 存原始记录、只追加；`OBSERVATIONS.md` 存未经确认的候选观察。

Daily 的触发依靠 Agent 遵循 Skill / 入口约定（包括会话结束或压缩前主动沉淀），不是后台定时任务。

## 手动检查与移除接入

```bash
# 单独接入或更新入口
python3 context-starter/init_context.py attach --target ~/my-context --clients codex,opencode

# 查看当前状态
python3 context-starter/init_context.py doctor --target ~/my-context
```

移除接入：删除 `~/.codex/AGENTS.md`、`~/.config/opencode/AGENTS.md` 中 `<!-- context-starter:begin -->` 到 `<!-- context-starter:end -->` 之间的区块，以及 `~/.agents/skills/daily-sediment/`；原文件备份在 `~/.context-starter/backups/`。已初始化的笔记库直接删除目标目录或自行保留。
