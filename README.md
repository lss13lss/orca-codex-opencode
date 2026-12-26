# Orca × Codex × OpenCode Go

在 Orca 的 Codex 终端提一次需求，左侧 GPT 负责规划和验收，右侧 DeepSeek Flash 1214 负责执行。Flash 完成后自动通知 GPT，右侧窗格保留，方便回看。

```mermaid
sequenceDiagram
    actor U as 用户
    participant G as Codex · GPT
    participant O as Orca
    participant F as OpenCode Go · Flash
    U->>G: 描述需求
    G->>O: 派发任务、文件范围和验收标准
    O->>F: 新建或复用右侧窗格
    Note over G: 结束本轮，等待唤醒
    F->>F: 实现、测试、自行排错
    F->>O: worker_done 回传结果
    O->>G: 唤醒主会话
    G->>U: 核对改动并汇报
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

在 Orca 打开一个允许使用第三方模型的项目，新建 **Codex CLI** 会话并选择 GPT。把下面这句话发给 Codex。

> 按体系一执行。请 Flash 计算 19、31、15、25 元四笔订单中退掉 15 元后的实收金额，不改文件。由 GPT 收到回执后独立复核。

看到右侧 Flash 执行、左侧 GPT 自动收到回执并确认 **75 元**，就跑通了。普通终端里的 Codex 不会自动分屏。

| 对 Codex 说 | 行为 |
| --- | --- |
| 正常描述需求 | GPT 判断是否值得派发，简单问答直接处理 |
| 按体系一执行 / 交给 Flash | 明确要求协作 |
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

1. **规划**　[Codex 原生子代理](https://learn.chatgpt.com/docs/agent-configuration/subagents)继承主会话的服务商。这里由 GPT 把目标、允许修改的文件和验收条件写成一份任务，通过 [Orca](https://orca.dev/docs/cli/orchestration) 调用独立登录的 OpenCode。
2. **分屏**　脚本用 `terminal split --direction vertical` 在右侧启动 `opencode --standalone`，通过进程级配置指定 `build` 和 Go 的 Flash。确认模型栏后才用 `worker-start --terminal` 投递。只复用当前会话创建的空闲专用窗格，已有其他分屏时另开标签页。
3. **回传**　Flash 自测后用 `worker_done` 返回摘要。GPT 等 Orca 通知，不反复查进度。收到结果后看关键改动和验证证据。规划、答疑和验收仍消耗 GPT 额度。
4. **隔离**　不会改写 OpenCode 全局设置。遇到已知的 Sisyphus 等自定义角色时，只在执行进程里临时禁用并核对 `build`。检测到 OmO 插件或无法确认角色时停止。两个终端共享项目文件，避免同时改同一文件，勿把密钥或受限资料交给执行模型。

## 排查与卸载

- **没有分屏**　确认从 Orca 本机终端新开了 Codex。请在 Codex 会话中让 GPT 运行 `python3 ~/.codex/skills/orca-flash/scripts/dispatch.py --check`。这一步依赖 Orca 和 Codex 注入的会话标识。
- **看不到模型栏**　拉宽窗口，核对右侧显示的模型和供应商。模型 ID 或 OpenCode 界面变更时，检查脚本的 `MODEL` 和 `flash_ready()`。回执不明时先查原任务，避免重复派发。
- **卸载**　在仓库根目录运行 `python3 setup_orca.py uninstall`。脚本移走本技能并删除自己添加的规则块，备份保存在 `~/.codex/backups/`。手动安装的内容需手动移除。如装过 OpenCode 角色套件，再删除 `~/.config/opencode/agents/` 中 5 个同名文件、`my-guide.md`，以及配置里对应的 `default_agent` 和 `instructions` 条目。Orca 官方技能与账号登录保留。
