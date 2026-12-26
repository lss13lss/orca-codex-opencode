#!/usr/bin/env python3
"""Install a local Codex skill. No API credentials or external Python packages required."""

import argparse
import datetime
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
SKILL = "orca-flash"
SRC = ROOT / "skills" / SKILL
FILES = ("SKILL.md", "scripts/dispatch.py")
BEGIN = "<!-- orca-flash:begin -->"
END = "<!-- orca-flash:end -->"


def home_dir():
    return Path(os.environ.get("CODEX_HOME") or "~/.codex").expanduser().resolve()


def rule_block():
    rule = (ROOT / "rules.md").read_text(encoding="utf-8").strip()
    return f"{BEGIN}\n{rule}\n{END}\n".encode()


def change(home, action, dry_run):
    rules = home / "AGENTS.md"
    dst = home / "skills" / SKILL
    for path in (rules, dst.parent, dst, home / "backups"):
        if path.is_symlink():
            raise ValueError(f"{path} 是符号链接。请先检查路径，改用手动安装。")
    original = rules.read_bytes() if rules.exists() else b""
    begin, end = BEGIN.encode(), END.encode()
    if original.count(begin) != original.count(end) or original.count(begin) > 1:
        raise ValueError("AGENTS.md 中的托管标记缺失或重复，请手动检查。")
    managed = begin in original
    if managed and (original.index(end) < original.index(begin) or not dst.is_dir()):
        raise ValueError("托管区或技能目录不完整，请先检查已有安装。")
    if not managed and dst.exists():
        raise ValueError(f"{dst} 已存在且不是本脚本管理的版本。保留原文件。")
    if action == "install":
        override = home / "AGENTS.override.md"
        if override.exists() and override.read_bytes().strip():
            raise ValueError("AGENTS.override.md 优先于 AGENTS.md，请按文档手动合并规则。")
        block = rule_block()
        for name in FILES:
            if not (SRC / name).is_file() or (SRC / name).is_symlink():
                raise ValueError(f"缺少源文件或遇到符号链接 {name}")
        if managed:
            if block in original and all(
                (dst / name).is_file() and (dst / name).read_bytes() == (SRC / name).read_bytes()
                for name in FILES
            ):
                print("已安装相同版本，无需改动。")
                return
            raise ValueError("已安装的规则或脚本不同。请先检查差异，卸载后再安装。")
        updated = original + (b"\n\n" if original else b"") + block
    else:
        if not managed:
            print("没有本脚本管理的安装。")
            return
        start, stop = original.index(begin), original.index(end) + len(end)
        if start >= 2 and original[start-2:start] == b"\n\n":
            start -= 2
        if original[stop:stop+1] == b"\n":
            stop += 1
        updated = original[:start] + original[stop:]

    print(f"{action}  {dst}\n规则文件  {rules}")
    if dry_run:
        print("预览结束，没有写入。")
        return
    backup = home / "backups" / ("orca-flash-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    backup.mkdir(parents=True, mode=0o700)
    if rules.exists():
        shutil.copy2(rules, backup / rules.name)
    print(f"备份  {backup}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=home) as temp:
        staged = Path(temp) / SKILL
        new_rules = Path(temp) / "AGENTS.md"
        new_rules.write_bytes(updated)
        new_rules.chmod((rules.stat().st_mode & 0o777) if rules.exists() else 0o600)
        if action == "install":
            for name in FILES:
                (staged / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(SRC / name, staged / name)
        if (rules.read_bytes() if rules.exists() else b"") != original:
            raise ValueError("安装过程中 AGENTS.md 被其他程序修改，已停止。")
        if action == "install":
            staged.rename(dst)
        else:
            dst.rename(backup / SKILL)
        try:
            if updated:
                new_rules.replace(rules)
            else:
                rules.unlink()
        except OSError:
            if action == "install":
                dst.rename(staged)
            else:
                (backup / SKILL).rename(dst)
            raise
    print("完成。请在 Orca 中新开 Codex CLI 会话。")


def doctor(home):
    """Probe without starting agents, installing plugins or reading auth files."""
    checks = []

    def check(title, condition):
        checks.append(bool(condition))
        print(("[OK] " if condition else "[缺失] ") + title)

    def output(*args):
        try:
            result = subprocess.run(args, text=True, stdin=subprocess.DEVNULL,
                                    capture_output=True, timeout=25)
            return result.stdout.strip() if result.returncode == 0 else ""
        except (OSError, subprocess.SubprocessError):
            return ""

    orca = os.getenv("ORCA_CLI_COMMAND") or ("orca-ide" if sys.platform.startswith("linux") else "orca")
    for cmd in (orca, "codex", "opencode"):
        version = output(cmd, "--version")
        check(f"{cmd}  {version.splitlines()[0] if version else '请检查 PATH'}", version)
    check("Orca 本机运行时", output(orca, "status", "--environment", "local", "--json"))
    check("Orca 官方 orchestration 技能",
          (Path.home() / ".agents/skills/orchestration/SKILL.md").is_file()
          or (home / "skills/orchestration/SKILL.md").is_file())
    check("Codex orca-flash 技能", all((home / "skills" / SKILL / name).is_file() for name in FILES))
    check("OpenCode Go 的 Flash 1214 模型",
          "opencode-go/deepseek-v4.1-flash" in output("opencode", "models").splitlines())
    print("此检查不验证订阅余额、模型实际推理或回传。可在 Codex 里用一句话试跑。")
    return 0 if all(checks) else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["install", "uninstall", "doctor"])
    parser.add_argument("--dry-run", action="store_true", help="预览文件改动")
    args = parser.parse_args()
    home = home_dir()
    if args.action == "doctor":
        return doctor(home)
    try:
        change(home, args.action, args.dry_run)
    except (ValueError, OSError) as exc:
        sys.exit(f"未完成。{exc}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
