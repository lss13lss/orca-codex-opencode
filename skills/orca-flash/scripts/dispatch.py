"""Dispatch one task from an Orca Codex terminal to OpenCode Go on this Mac."""

import argparse
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import time

MODEL = "opencode-go/deepseek-v4.1-flash"
CUSTOM_ROLES = {"sisyphus", "sisyphus-junior", "prometheus", "librarian", "oracle", "hephaestus"}
ORCA = (os.getenv("ORCA_CLI_COMMAND")
        or ("orca-dev" if os.getenv("ORCA_DEV_REPO_ROOT") else None)
        or ("orca-ide" if sys.platform.startswith("linux") else "orca"))
OMO = re.compile(r"oh[-_]?my[-_]?open(?:code|agent)|\bomo\b|\bsisyphus\b|\bhephaestus\b", re.I)
WORKER = """你是本次任务的唯一 Flash 执行者。按本次任务、Orca Dispatch 指示和任务范围完成所需调研、改动、文档、验证与排错，交付完整结果。只读任务不要求改文件或补文档。只用本会话的 OpenCode Go Flash，禁止启动其他 Agent、OmO、Orca Worker 或 Codex，不改模型。遵守现有权限，保护无关改动，不输出密钥或私人信息。
普通问题自行排查。进度可写 task-update --note，仅需关键决策或确实无法自行解决时向协调者上报。按 Orca 指示用 worker_done 回传一次精简结果，列出改动文件、验证命令与结果、剩余风险或阻塞，省略长日志。"""


def probe(args, cwd=None):
    return subprocess.run(args, cwd=cwd, text=True, stdout=subprocess.PIPE,
                          stdin=subprocess.DEVNULL, check=True, timeout=30).stdout


def local(*args):
    reply = json.loads(probe([ORCA, *args, "--environment", "local", "--json"]))
    if not reply.get("ok"):
        raise ValueError("Orca 无法确认当前工作区或模型")
    return reply["result"]


def worker_env():
    """Override only this OpenCode 2 process. Leave the user's defaults intact."""
    cfg = {"model": MODEL, "default_agent": "build", "agent": {"build": {"model": MODEL}}}
    cfg["agent"].update({role: {"disable": True} for role in sorted(CUSTOM_ROLES)})
    inline = json.dumps(cfg, separators=(",", ":"))
    return ["env", "OPENCODE_CONFIG_CONTENT=" + inline]


def shell_command(root):
    exe = shutil.which("opencode")
    if not exe:
        raise ValueError("没有找到 OpenCode CLI")
    return shlex.join([*worker_env(), exe, "--standalone", str(root)])


def verify_build(root):
    entries = json.loads(probe([*worker_env(), "opencode", "debug", "agents", "--standalone"], root))
    agents = {a["id"].lower(): a for a in entries}
    if CUSTOM_ROLES.intersection(agents):
        raise ValueError("角色未隔离，保留原角色配置，暂停派发")
    build = agents.get("build")
    if build is None:
        raise ValueError("未找到 build 角色，保留原角色配置，暂停派发")
    expected = {"providerID": "opencode-go", "id": MODEL.split("/")[1]}
    model = build.get("model")
    if model == expected:
        return
    if model is not None:
        raise ValueError("build 模型不符，保留原角色配置，暂停派发")
    config = json.loads(probe([*worker_env(), "opencode", "debug", "config", "--standalone"], root))
    document = config[-1] if isinstance(config, list) and config else None
    info = document.get("info") if isinstance(document, dict) else None
    config_agents = info.get("agents") if isinstance(info, dict) else None
    build_config = config_agents.get("build") if isinstance(config_agents, dict) else None
    expected_config = {"providerID": "opencode-go", "model": MODEL.split("/")[1]}
    if not (isinstance(document, dict) and document.get("type") == "document"
            and "path" not in document and isinstance(info, dict)
            and info.get("default_agent") == "build"
            and info.get("model") == expected_config and isinstance(build_config, dict)
            and build_config.get("model") == expected_config):
        raise ValueError("隔离配置与 build 模型不符，保留原角色配置，暂停派发")


def pane_record():
    # Only reuse a pane opened for this exact Codex thread and terminal.
    key = os.environ["CODEX_THREAD_ID"] + "." + os.environ["ORCA_TERMINAL_HANDLE"]
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+", key):
        raise ValueError("Orca 或 Codex 标识异常")
    home = Path(os.environ["CODEX_HOME"]).expanduser() if os.getenv("CODEX_HOME") else Path.home() / ".codex"
    return home / ".tmp" / "orca-flash" / (key + ".json")


def layout():
    view = local("terminal", "list", "--worktree", "current", "--include-visual-layouts")
    here = os.environ["ORCA_TERMINAL_HANDLE"]
    terminals = {t["handle"]: t for t in view["terminals"]}
    parent = terminals.get(here)
    if not parent or parent.get("agentIdentity") != "codex":
        raise ValueError("无法确认左侧 Codex 终端")
    groups = [w["root"] for w in view["visualLayouts"]]
    while groups:
        group = groups.pop()
        for tab in group.get("tabs", []):
            if tab["tabId"] == parent["tabId"]:
                return tab["panes"], terminals
        groups.extend(group[k] for k in ("first", "second") if k in group)
    raise ValueError("找不到当前 Codex 标签页的布局")


def right_pane(panes, terminals):
    if (panes.get("direction") == "vertical"
            and panes["first"].get("handle") == os.environ["ORCA_TERMINAL_HANDLE"]):
        return terminals.get(panes["second"].get("handle"))
    return None


def flash_ready(pane):
    # Check the idle model selector only. Never print the terminal's content.
    return (pane and pane.get("connected") and not pane.get("orphaned")
            and pane.get("agentIdentity") == "opencode"
            and "DeepSeek V4.1 Flash 1214 OpenCode Go" in (pane.get("preview") or "")[-600:])


def remember(pane):
    path = pane_record()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.write_text(json.dumps([pane["handle"], pane["incarnationId"]]), encoding="utf-8")


def await_new_terminal(created, *, split):
    target = created["handle"]
    wait = local("terminal", "wait", "--terminal", target, "--for", "tui-idle",
                 "--timeout-ms", "20000")["wait"]
    if not wait["satisfied"]:
        raise ValueError("终端启动超时，未投递任务")
    # An idle shell can precede the model selector. This ends before dispatch.
    for delay in (0, 0.3, 0.7, 1, 1.5, 2, 3):
        if delay:
            time.sleep(delay)
        panes, terminals = layout()
        pane = right_pane(panes, terminals) if split else terminals.get(target)
        if pane and (pane["handle"] != target or (split and pane["leafId"] != created["leafId"])):
            raise ValueError("分屏已变化，未投递任务")
        if flash_ready(pane):
            if split:
                remember(pane)
            return target
    raise ValueError("新终端未确认 Flash 1214 和 OpenCode Go，未投递任务")


def prepare_pane(root):
    """Return our idle right pane, or leave an unrelated split alone."""
    here = os.environ["ORCA_TERMINAL_HANDLE"]
    panes, terminals = layout()
    if panes.get("handle") == here:
        created = local("terminal", "split", "--terminal", here, "--direction", "vertical",
                        "--command", shell_command(root))["split"]
        return await_new_terminal(created, split=True)

    right = right_pane(panes, terminals)
    path = pane_record()
    if not right or not path.is_file():
        return None
    if json.loads(path.read_text()) != [right["handle"], right["incarnationId"]]:
        return None
    # An in-progress worker must never get a second, unrelated brief.
    run = local("orchestration", "run-current").get("runId")
    if run:
        rows = local("orchestration", "worker-list", "--run", run, "--limit", "100")["workers"]
        if any(w.get("terminal") == right["handle"] and w["state"] not in
               ("succeeded", "failed", "stopped") for w in rows):
            raise ValueError("右侧 Flash 仍有任务，先等回执，不重复派发")
    pane_key = right["tabId"] + ":" + right["leafId"]
    agents = local("agent", "list", "--worktree", "current")["agents"]
    idle = any(a.get("paneKey") == pane_key and a.get("agent") == "opencode"
               and a.get("state") == "done" for a in agents)
    return right["handle"] if idle and flash_ready(right) else None


def preflight():
    if not (os.getenv("ORCA_TERMINAL_HANDLE") and os.getenv("CODEX_THREAD_ID")):
        raise ValueError("请在 Orca 里的 Codex 主会话中派发")
    ws = local("worktree", "show", "--worktree", "current")["worktree"]
    root = Path(ws["path"]).resolve()
    if (ws["hostId"] != "local" or ws["id"] != os.getenv("ORCA_WORKTREE_ID")
            or root not in (Path.cwd(), *Path.cwd().parents)):
        raise ValueError("当前目录与 Orca 本机工作区不符")
    plugins = probe(["opencode", "plugin", "list"], root)
    agents = json.loads(probe(["opencode", "debug", "agents"], root))
    names = [entry["id"] for entry in agents]
    if OMO.search(plugins) or any(OMO.search(n) and n.lower() not in CUSTOM_ROLES for n in names):
        raise ValueError("OpenCode 检出 OmO 插件或未识别的编排角色，保留原配置，暂停派发")
    if "build" not in names:
        raise ValueError("未找到 OpenCode 的内置 build 角色")
    custom = any(n.lower() in CUSTOM_ROLES for n in names)
    if custom:
        verify_build(root)
    catalog = local("agent", "models", "--agent", "opencode", "--worktree", "current")
    if catalog["agent"] != "opencode" or MODEL not in {m["id"] for m in catalog["models"]}:
        raise ValueError(f"当前 Orca 工作区没有可用的 {MODEL}")
    return root, custom


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true", help="只检查派发条件")
    action.add_argument("--spec", help="任务说明")
    action.add_argument("--spec-file", type=Path, help="UTF-8 任务说明文件")
    parser.add_argument("--tab", action="store_true", help="使用独立的新标签页并保留")
    args = parser.parse_args()
    try:
        task = args.spec_file.read_text(encoding="utf-8") if args.spec_file else args.spec
        if not args.check and not task.strip():
            parser.error("任务内容不能为空")
        root, custom = preflight()
        if not args.check:
            handle = None if args.tab else prepare_pane(root)
            split = bool(handle)
            if not split and custom:
                created = local("terminal", "create", "--worktree", "current", "--title", "Flash",
                                "--command", shell_command(root))["terminal"]
                handle = await_new_terminal(created, split=False)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        sys.exit(f"未派发。{error}")
    if args.check:
        print(f"检查通过。{root} → opencode → {MODEL}，未启动 Worker。")
        return
    # Inherit the original receipt and recovery commands. Never retry a dispatch.
    target = (["--terminal", handle] if handle else
              ["--worktree", "current", "--agent", "opencode", "--model", MODEL])
    print("在 Codex 右侧执行，完成后保留。" if split else
          "保留现有布局，改在独立 OpenCode 标签页执行并保留。", file=sys.stderr)
    command = [ORCA, "orchestration", "worker-start", "--environment", "local",
               *target, "--keep-open", "--spec-file", "-", "--json"]
    result = subprocess.run(command, input=f"{task.strip()}\n\n{WORKER}\n", text=True, cwd=root)
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
