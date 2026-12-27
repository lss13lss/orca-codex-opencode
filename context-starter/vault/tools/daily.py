#!/usr/bin/env python3
"""Daily 沉淀辅助脚本：新建 Daily 文档、维护 INDEX、检查索引一致性。"""
import argparse
import datetime
import re
import sys
from pathlib import Path

VAULT = Path(__file__).resolve().parents[1]
DAILY = VAULT / "05-成长/对话成长/上下文系统/daily"
INDEX = DAILY / "INDEX.md"
TEMPLATE = DAILY / "_TEMPLATE.md"
RESERVED = {"INDEX.md", "_TEMPLATE.md", "README.md"}
BAD_FILENAME = re.compile(r'[\\/:*?"<>|#^\[\]()\s]+')
ENTRY_RE = re.compile(r"(?m)^- \[[^\]]+\]\(([^()\s]+\.md)\)")


def slugify(title):
    slug = BAD_FILENAME.sub("-", title.strip()).strip("-")
    return slug[:48] or "未命名"


def add_index_entry(day, title, filename, category, summary):
    lines = INDEX.read_text(encoding="utf-8").splitlines()
    heading = f"## {category}"
    entry = f"- [{day} {title}]({filename}) — {summary}"
    if heading in lines:
        start = lines.index(heading)
        end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
        section = [line for line in lines[start + 1:end] if line.strip() != "暂无"]
        while section and not section[0].strip():
            section.pop(0)
        new_section = [""] + [entry] + section
        if not section or section[-1].strip():
            new_section.append("")
        lines[start + 1:end] = new_section
    else:
        while lines and not lines[-1].strip():
            lines.pop()
        lines += ["", heading, "", entry, ""]
    INDEX.write_text("\n".join(lines) + "\n", encoding="utf-8")


def cmd_new(args):
    try:
        day = datetime.date.fromisoformat(args.date).isoformat() if args.date else datetime.date.today().isoformat()
    except ValueError:
        sys.exit(f"日期格式应为 YYYY-MM-DD：{args.date}")
    slug = BAD_FILENAME.sub("-", args.slug.strip()).strip("-") if args.slug else slugify(args.title)
    slug = slug[:48] or slugify(args.title)
    path = DAILY / f"{day}-{slug}.md"
    if path.exists():
        sys.exit(f"文件已存在：{path}\n同主题请直接编辑原文档，或换个标题。")
    if not TEMPLATE.is_file() or not INDEX.is_file():
        sys.exit("缺少 daily/_TEMPLATE.md 或 daily/INDEX.md，请检查上下文库是否完整。")
    safe_title = args.title.replace('"', "'")
    content = TEMPLATE.read_text(encoding="utf-8")
    content = content.replace("{{TITLE}}", safe_title).replace("{{DATE}}", day).replace("{{CATEGORY}}", args.category)
    path.write_text(content, encoding="utf-8")
    link_title = args.title.replace("[", "【").replace("]", "】")
    add_index_entry(day, link_title, path.name, args.category, args.summary or "（待补充摘要）")
    print(path)
    return 0


def cmd_check(args):
    if not INDEX.is_file():
        print(f"[缺失] {INDEX}")
        return 1
    issues = []
    docs = sorted(p.name for p in DAILY.glob("*.md") if p.name not in RESERVED)
    linked = []
    for target in ENTRY_RE.findall(INDEX.read_text(encoding="utf-8")):
        linked.append(target)
        if not (DAILY / target).is_file():
            issues.append(f"索引指向不存在的文件：{target}")
    for name in docs:
        if name not in linked:
            issues.append(f"文档未加入索引：{name}")
    if issues:
        for issue in issues:
            print("[问题] " + issue)
        return 1
    print(f"[OK] Daily 索引有效：{len(docs)} 篇文档")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_new = sub.add_parser("new", help="用模板新建一篇 Daily 并写入 INDEX")
    p_new.add_argument("--title", required=True, help="主题标题")
    p_new.add_argument("--category", default="工作与项目", help="INDEX 中的分类（默认：工作与项目）")
    p_new.add_argument("--summary", default="", help="一句话摘要")
    p_new.add_argument("--date", default="", help="日期 YYYY-MM-DD（默认今天）")
    p_new.add_argument("--slug", default="", help="文件名中的主题部分（默认取标题）")
    p_new.set_defaults(func=cmd_new)

    p_check = sub.add_parser("check", help="检查 INDEX 与 Daily 文件是否一致")
    p_check.set_defaults(func=cmd_check)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
