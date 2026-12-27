# Orca × Codex × OpenCode Go

在 Orca 的 Codex 终端提一次需求，左侧 GPT 定方案、关键决策和验收，右侧 DeepSeek Flash 1214 默认完整执行复杂任务。Flash 完成后自动通知 GPT，右侧窗格保留，方便回看。

```mermaid
sequenceDiagram
    actor U as 用户
    participant G as Codex · GPT
    participant O as Orca
    participant F as OpenCode Go · Flash
    U->>G: 描述需求
    G->>O: 动手前一次派发主交付物、范围与验收
    O->>F: 新建或复用右侧窗格
    Note over G: 结束本轮，等待唤醒
    F->>F: 按范围调研、实现、验证或补文档并排错
    F->>O: worker_done 回传结果
    O->>G: 唤醒主会话
    G->>U: 核查证据并汇报，讲明双方实际做了什么
```

## 换一台 Mac 怎么复刻

实测组合为 macOS、Orca 1.4.320、Codex CLI 0.179.0、OpenCode 2.6.6。需要 Git、Python 3.10+ 和 npm。其他系统尚未验证。

### 1. 安装工具，分别登录

安装并打开 [Orca](https://orca.dev/docs/install)，在 **Settings → General → Orca CLI** 注册命令，重新打开终端。已有两个 CLI 时可跳过第一行。

```bash
npm install -g @openai/codex@0.179.0 @opencode/cli@2.6.6
codex login
opencode
```

[Codex](https://developers.openai.com/codex/cli/) 选 ChatGPT 登录。在 OpenCode 里输入 `/connect`，选择 OpenCode，登录拥有 [Go 订阅](https://opencode.ai/docs/console/go/) 的工作区。退出后核对模型和两个 CLI。

```bash
opencode models | grep -Fx 'opencode-go/deepseek-v4.1-flash'
orca agent installed
```

第一条应输出完整模型 ID，第二条应有 `codex` 和 `opencode`。主会话保持 GPT，无需给 Codex 配 Go 的 API Key。

### 2. 安装协作规则

```bash
git clone https://github.com/lss13lss/orca-codex-opencode.git
cd orca-codex-opencode
orca skills install --skill orchestration --agent codex,opencode
python3 setup_orca.py install
python3 setup_orca.py doctor
```

Orca 的 [orchestration 技能](https://orca.dev/docs/cli/skills) 负责两个 CLI 之间的消息交接。安装脚本将 [调度规则](rules.md) 追加到 `~/.codex/AGENTS.md`，把 [技能](skills/orca-flash/SKILL.md) 和 [派发脚本](skills/orca-flash/scripts/dispatch.py) 复制到 `~/.codex/skills/orca-flash/`。如设置了 `CODEX_HOME`，安装和启动 Codex 时要保持一致。

安装前可用 `python3 setup_orca.py install --dry-run` 预览。已有指令会备份，同名手动安装不会被覆盖。若已有 `AGENTS.override.md`，请把 [规则](rules.md) 手动合入该文件，并将 `skills/orca-flash` 复制到 Codex 的 `skills/` 目录。

### 3. 在 Orca 里使用

在 Orca 打开一个允许使用第三方模型的项目，新建 **Codex CLI** 会话并选择 GPT。先按下面这句只读示例联调，确认右侧 Flash 执行、左侧 GPT 自动收到回执并确认 **75 元**，就跑通了。

> 按体系一执行。请 Flash 计算 19、31、15、25 元四笔订单中退掉 15 元后的实收金额，不改文件。由 GPT 收到回执后独立复核。

普通终端里的 Codex 不会自动分屏。仅本机 Orca 里的 Codex GPT 主会话自动适用，非 GPT 会话、已派发的 Worker 和 Orca 外的会话不自动派发，用户明确指定的方式优先。

实际开发时可以这样提需求，请按项目替换文件路径。

> 按体系一执行。为 `src/orders.py` 实现订单导入按订单 ID 去重并保留最后一条，补齐对应测试并更新 README 的导入说明。只改 `src/orders.py`、`tests/test_orders.py`、`README.md`，用仓库现有 pytest 命令验证并自行排错，交付改动摘要、验证结果和剩余风险。GPT 收到回执后按验收条件核查。

| 对 Codex 说 | 行为 |
| --- | --- |
| 正常描述需求 | 复杂任务先交给 Flash 完整执行。简单问答、轻量改动和只要方案由 GPT 直接处理 |
| 按体系一执行 / 交给 Flash | 明确要求就派发，任务简单也照做 |
| 只讨论或解释协作机制 | 无需派发 |
| 只用 GPT | 本次不派发 |
| 交给 Flash，这次用独立标签页 | 新开会话，隔离上一次的上下文 |

### 4. 可选：独立使用 OpenCode 的角色套件

上面的协作体系不依赖自定义角色，可跳过本节。若想像单机 OpenCode 一样使用 Sisyphus 协调者和子代理，把 [agents](opencode/agents/) 复制到 `~/.config/opencode/agents/`，把 [my-guide.md](opencode/my-guide.md) 复制到 `~/.config/opencode/`：

```bash
mkdir -p ~/.config/opencode/agents
cp opencode/agents/*.md ~/.config/opencode/agents/
cp opencode/my-guide.md ~/.config/opencode/
```

然后在 `~/.config/opencode/opencode.jsonc`（旧配置若为 `opencode.json`，改对应文件）里加 `"default_agent": "sisyphus"`，并在 `"instructions"` 数组末尾追加 `my-guide.md` 的绝对路径，例如 `"/Users/<你的用户名>/.config/opencode/my-guide.md"`。保留原有 `model`、`provider` 和 API Key，不要写 `~`。重启 `opencode` 后默认进入 Sisyphus；`sisyphus-junior`、`oracle`、`librarian` 已锁定 `opencode-go/deepseek-v4.1-flash`，`sisyphus` 与 `prometheus` 继承全局默认模型。体系一派发任务时，脚本只在 Worker 进程里临时禁用这些自定义角色并使用 `build`，不影响独立使用。`my-guide.md` 可按自己的沟通偏好修改。

## 调度逻辑

1. **规划**　GPT 明确交付物、可改范围和验收条件，通过 [Orca](https://orca.dev/docs/cli/orchestration) 把完整任务交给一个独立登录的 OpenCode Go Flash。跨文件修改、多步排错、调研后实现、编写完整文档和批处理都适用。除非任务本身只要求验证，否则第一条派发就要包含主要交付物。Flash 自行排错，遇到关键决策或无法解决的阻塞再请 GPT 介入。规划、答疑和验收仍消耗 GPT 额度。
2. **分屏**　脚本用 `terminal split --direction vertical` 在右侧启动 `opencode --standalone`，通过进程级配置指定 `build` 和 Go 的 Flash。确认模型栏后才用 `worker-start --terminal` 投递。只复用当前会话创建的空闲专用窗格，已有其他分屏时另开标签页。
3. **回传**　Flash 用 `worker_done` 返回摘要。GPT 等 Orca 自动唤醒，不反复查进度或重复派发。收到结果后对照验收条件核查关键差异和验证证据，不平行重做，缺陷用原 dispatch 发回返工。最终向用户讲明 GPT 与 Flash 各自实际做了什么。
4. **隔离**　独立使用 OpenCode 的配置保持不变。只在 Flash 进程中禁用已知的自定义角色。如果角色列表未显示模型，脚本再用 `opencode debug config --standalone` 核对默认角色为 `build`，且全局和角色模型均为 Go 的 Flash。检测到 OmO 插件、角色未隔离或模型无法确认时暂停。两个终端共享项目目录，请勿将密钥或受限资料交给执行模型。

## 排查与卸载

- **没有分屏**　确认从 Orca 本机终端新开了 Codex。请在 Codex 会话中让 GPT 运行 `python3 ~/.codex/skills/orca-flash/scripts/dispatch.py --check`。这一步依赖 Orca 和 Codex 注入的会话标识。
- **看不到模型栏**　拉宽窗口，核对右侧显示的模型和供应商。模型 ID 或 OpenCode 界面变更时，检查脚本的 `MODEL` 和 `flash_ready()`。派发失败按官方恢复指引处理，状态不明时先核对原任务，受阻或回执不明时说明具体原因，禁止擅自改模型、重复派发或接管。
- **卸载**　在仓库根目录运行 `python3 setup_orca.py uninstall`。脚本移走本技能并删除自己添加的规则块，备份保存在 `~/.codex/backups/`。手动安装的内容需手动移除。如装过 OpenCode 角色套件，再删除 `~/.config/opencode/agents/` 中 5 个同名文件、`my-guide.md`，以及配置里对应的 `default_agent` 和 `instructions` 条目。Orca 官方技能与账号登录保留。

## 附：个人上下文笔记库（context-starter）

仓库里的 [`context-starter/`](context-starter/README.md) 另附一套独立的个人上下文笔记库空模板与初始化脚本：`USER` / `COMMUNICATION` / `CURRENT` / `BOOTSTRAP` / `OBSERVATIONS` 模板、`Daily` 沉淀 Skill 与索引工具，不依赖 Orca。用 `python3 context-starter/init_context.py install --target ~/my-context --attach codex,opencode` 创建并接入客户端，详见 [context-starter/README.md](context-starter/README.md)。
