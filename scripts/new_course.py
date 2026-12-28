#!/usr/bin/env python3
"""一键创建符合 usst-icicles 规范的新课程骨架。

用法：
  python scripts/new_course.py "大学英语(1)"
  python scripts/new_course.py "数据结构" --alias 数结 --alias "Data Structures"
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COURSES_DIR = ROOT / "courses"


def main() -> int:
    parser = argparse.ArgumentParser(description="创建符合 usst-icicles 规范的课程目录骨架")
    parser.add_argument("name", help="课程名称（同时作为 courses/ 下的文件夹名）")
    parser.add_argument("--alias", action="append", default=[], help="可选简称/别名，可重复传入")
    args = parser.parse_args()

    name = args.name.strip()
    if not name or "/" in name or "\\" in name:
        print("错误：课程名不能为空，且不能包含路径分隔符。", file=sys.stderr)
        return 1

    course_dir = COURSES_DIR / name
    if course_dir.exists():
        print(f"错误：目录已存在：{course_dir}", file=sys.stderr)
        return 1

    course_dir.mkdir(parents=True, exist_ok=False)
    meta: dict[str, object] = {"name": name}
    aliases = [a.strip() for a in args.alias if a.strip() and a.strip() != name]
    if aliases:
        meta["aliases"] = list(dict.fromkeys(aliases))

    (course_dir / "course.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (course_dir / "README.md").write_text(f"# {name}\n", encoding="utf-8")
    for sub in ("试卷", "课件", "资料"):
        sdir = course_dir / sub
        sdir.mkdir()
        (sdir / ".gitkeep").write_text("", encoding="utf-8")

    print(f"已创建课程骨架：{course_dir.relative_to(ROOT).as_posix()}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
