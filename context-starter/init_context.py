#!/usr/bin/env python3
"""初始化个人上下文笔记库（context-starter），并可接入 Codex / OpenCode。

用法：
  python3 init_context.py install --target ~/my-context --name "你的名字"
  python3 init_context.py attach --target ~/my-context --clients codex,opencode
  python3 init_context.py doctor --target ~/my-context
"""
import argparse
import datetime
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TEMPLATE_VAULT = ROOT / "vault"
BOOTSTRAP_REL = "05-成长/对话成长/上下文系统/BOOTSTRAP.md"
REQUIRED = (
    "AGENTS.md",
    "05-成长/对话成长/上下文系统/BOOTSTRAP.md",
    "05-成长/对话成长/上下文系统/CARD.md",
    "05-成长/对话成长/上下文系统/CURRENT.md",
    "05-成长/对话成长/上下文系统/daily/INDEX.md",
    "05-成长/对话成长/上下文系统/daily/_TEMPLATE.md",
    "05-成长/对话成长/上下文系统/daily/README.md",
    "05-成长/对话成长/个人画像/USER.md",
    "05-成长/对话成长/个人画像/COMMUNICATION.md",
    "05-成长/对话成长/会话记录/OBSERVATIONS.md",
    "tools/read_context.py",
    "tools/daily.py",
    "skills/daily-sediment/SKILL.md",
)
BEGIN = "<!-- context-starter:begin -->"
END = "<!-- context-starter:end -->"
CLIENTS = ("codex", "opencode")


def codex_home():
    return Path(os.environ.get("CODEX_HOME") or "~/.codex").expanduser()


def opencode_home():
    return Path(os.environ.get("OPENCODE_CONFIG_DIR") or "~/.config/opencode").expanduser()


def skill_path():
    return Path("~/.agents/skills/daily-sediment/SKILL.md").expanduser()


def client_target(client):
    if client == "codex":
        return codex_home() / "AGENTS.md"
    if client == "opencode":
        return opencode_home() / "AGENTS.md"
    raise ValueError(f"未知客户端：{client}")


def parse_clients(value):
    if not value:
        return []
    clients = []
    for raw in value.split(","):
        item = raw.strip().lower()
        if not item:
            continue
        if item not in CLIENTS:
            raise ValueError(f"未知客户端：{item}（可选：{', '.join(CLIENTS)}）")
        if item not in clients:
            clients.append(item)
    return clients


def make_block(vault):
    bootstrap = vault / BOOTSTRAP_REL
    return "\n".join([
        BEGIN,
        "## 个人上下文库",
        "",
        "开始任何实质性任务前，完整读取：",
        "",
        f"`{bootstrap}`",
        "",
        "按该入口按需加载；检索过往任务细节或沉淀本轮对话时，遵循入口里的 Daily 约定。",
        END,
    ])


def upsert_block(text, block):
    begin_count, end_count = text.count(BEGIN), text.count(END)
    if begin_count == 0 and end_count == 0:
        prefix = text.rstrip("\n")
        return ((prefix + "\n\n") if prefix else "") + block + "\n"
    if begin_count != 1 or end_count != 1:
        raise ValueError("托管标记缺失或重复，请手动检查")
    start, end = text.index(BEGIN), text.index(END)
    if end < start:
        raise ValueError("托管标记顺序不正确，请手动检查")
    return text[:start] + block + text[end + len(END):]


def backup_root():
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    return Path.home() / ".context-starter" / "backups" / stamp


def backup_file(path, backup_dir, name):
    backup_dir.mkdir(parents=True, exist_ok=True)
    dest = backup_dir / name
    counter = 1
    while dest.exists():
        dest = backup_dir / f"{name}.{counter}"
        counter += 1
    shutil.copy2(path, dest)


def write_with_backup(path, content, backup_dir, backup_name, dry_run):
    path.parent.mkdir(parents=True, exist_ok=True)
    old = path.read_text(encoding="utf-8") if path.exists() else None
    if old == content:
        print(f"[已是最新] {path}")
        return False
    if dry_run:
        print(f"[预览] 写入 {path}")
        return True
    if old is not None:
        backup_file(path, backup_dir, backup_name)
    path.write_text(content, encoding="utf-8")
    print(f"[已写入] {path}")
    return True


def do_attach(vault, clients, backup_dir, dry_run):
    if not (vault / BOOTSTRAP_REL).is_file():
        raise ValueError(f"找不到 {vault / BOOTSTRAP_REL}，请确认 --target 指向已初始化的上下文库")
    block = make_block(vault)
    changed = False
    for client in clients:
        path = client_target(client)
        old = path.read_text(encoding="utf-8") if path.exists() else ""
        try:
            new = upsert_block(old, block)
        except ValueError as exc:
            raise ValueError(f"{path}：{exc}")
        changed |= write_with_backup(path, new, backup_dir, f"{client}-{path.name}", dry_run)
    skill = vault / "skills" / "daily-sediment" / "SKILL.md"
    if skill.is_file():
        changed |= write_with_backup(
            skill_path(), skill.read_text(encoding="utf-8"), backup_dir, "daily-sediment-SKILL.md", dry_run
        )
    return changed


def do_install(args):
    target = Path(args.target).expanduser().resolve()
    values = {
        "NAME": args.name.strip() or "（待填写）",
        "DATE": datetime.date.today().isoformat(),
        "TIMEZONE": args.timezone,
        "LANGUAGE": args.language,
        "VAULT_PATH": str(target),
    }
    if target.exists() and any(target.iterdir()):
        raise ValueError(f"目标目录非空：{target}\n请换一个新目录，或自行清理后重试")
    files = sorted(p for p in TEMPLATE_VAULT.rglob("*") if p.is_file())
    print(f"目标：{target}（{len(files)} 个文件）")
    if args.dry_run:
        print("预览结束，没有写入。")
        return 0
    target.mkdir(parents=True, exist_ok=True)
    for src in files:
        rel = src.relative_to(TEMPLATE_VAULT)
        dest = target / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix == ".md":
            text = src.read_text(encoding="utf-8")
            for key, value in values.items():
                text = text.replace("{{" + key + "}}", value)
            dest.write_text(text, encoding="utf-8")
        else:
            shutil.copy2(src, dest)
    print(f"已创建：{target}")
    clients = parse_clients(args.attach)
    if clients:
        do_attach(target, clients, backup_root(), False)
    print("下一步：")
    print(f"  1) 填 {target}/05-成长/对话成长/个人画像/USER.md、COMMUNICATION.md，并在 CURRENT.md 写 1-2 条当前目标")
    print(f"  2) 验证：python3 \"{target}/tools/read_context.py\"")
    print(f"  3) 接入客户端（如未自动接入）：python3 \"{ROOT / 'init_context.py'}\" attach --target \"{target}\" --clients codex,opencode")
    print("  4) 对 Agent 说「把这轮沉淀一下」，会写入 Daily 并更新索引")
    return 0


def do_attach_cli(args):
    target = Path(args.target).expanduser().resolve()
    clients = parse_clients(args.clients)
    if not clients:
        raise ValueError("请用 --clients 指定至少一个客户端：codex,opencode")
    backup_dir = backup_root()
    changed = do_attach(target, clients, backup_dir, args.dry_run)
    if changed and not args.dry_run:
        print(f"备份目录：{backup_dir}")
    return 0


def do_doctor(args):
    target = Path(args.target).expanduser().resolve()
    ok = True
    print(f"检查：{target}")
    for rel in REQUIRED:
        condition = (target / rel).is_file()
        print(("[OK] " if condition else "[缺失] ") + rel)
        ok &= condition
    if (target / "tools/read_context.py").is_file():
        try:
            result = subprocess.run(
                [sys.executable, str(target / "tools/read_context.py")],
                text=True, capture_output=True, timeout=20,
            )
            passed = result.returncode == 0 and bool(result.stdout.strip())
        except (OSError, subprocess.SubprocessError) as exc:
            result = None
            passed = False
            print(f"[失败] tools/read_context.py：{exc}")
        if result is not None:
            print(("[OK] " if passed else "[失败] ") + "tools/read_context.py 输出默认上下文")
            if not passed:
                print((result.stderr or result.stdout).strip())
        ok &= passed
    if (target / "tools/daily.py").is_file():
        try:
            result = subprocess.run(
                [sys.executable, str(target / "tools/daily.py"), "check"],
                text=True, capture_output=True, timeout=20,
            )
            passed = result.returncode == 0
        except (OSError, subprocess.SubprocessError) as exc:
            result = None
            passed = False
            print(f"[失败] tools/daily.py check：{exc}")
        if result is not None:
            print(("[OK] " if passed else "[失败] ") + "tools/daily.py check（Daily 索引）")
            if not passed:
                print((result.stderr or result.stdout).strip())
        ok &= passed
    bootstrap = str(target / BOOTSTRAP_REL)
    for client in CLIENTS:
        path = client_target(client)
        text = path.read_text(encoding="utf-8", errors="ignore") if path.is_file() else ""
        attached = BEGIN in text and bootstrap in text
        print(("[OK] " if attached else "[未接入] ") + f"{client}：{path}")
    skill = skill_path()
    print(("[OK] " if skill.is_file() else "[未接入] ") + f"Daily Skill：{skill}")
    return 0 if ok else 1


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_install = sub.add_parser("install", help="创建新的上下文库")
    p_install.add_argument("--target", default="~/my-context", help="目标目录（默认 ~/my-context，必须为空或不存在）")
    p_install.add_argument("--name", default="", help="你的名字或称呼（可留空，之后手填）")
    p_install.add_argument("--language", default="中文", help="常用语言（默认：中文）")
    p_install.add_argument("--timezone", default="Asia/Shanghai", help="时区（默认：Asia/Shanghai）")
    p_install.add_argument("--attach", default="", help="同时接入的客户端：codex,opencode（可省略）")
    p_install.add_argument("--dry-run", action="store_true", help="只预览，不写文件")
    p_install.set_defaults(func=do_install)

    p_attach = sub.add_parser("attach", help="把入口写入全局 AGENTS.md 并安装 Daily Skill")
    p_attach.add_argument("--target", required=True, help="已初始化的上下文库目录")
    p_attach.add_argument("--clients", default="codex,opencode", help="要接入的客户端：codex,opencode（默认都接）")
    p_attach.add_argument("--dry-run", action="store_true")
    p_attach.set_defaults(func=do_attach_cli)

    p_doctor = sub.add_parser("doctor", help="检查上下文库是否完整、可读")
    p_doctor.add_argument("--target", required=True)
    p_doctor.set_defaults(func=do_doctor)

    args = parser.parse_args()
    try:
        return args.func(args)
    except (ValueError, OSError) as exc:
        sys.exit(f"未完成：{exc}")


if __name__ == "__main__":
    sys.exit(main())
