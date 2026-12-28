#!/usr/bin/env python3
"""使用 Zensical 将 dist/index.json 与 courses/ 编译为静态文档站点并合并进 dist/。

用法：
  python scripts/build_index.py
  python scripts/build_site.py
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
COURSES_DIR = ROOT / "courses"
DIST_DIR = ROOT / "dist"
INDEX_JSON = DIST_DIR / "index.json"
BUILD_DIR = ROOT / ".site_build"

RESERVED_DIST_NAMES = {"index.json", "contributors.svg", "_headers", "files"}

KIND_LABELS = {
    "paper": "试卷",
    "slides": "课件",
    "material": "资料",
}
KIND_ORDER = {"paper": 0, "slides": 1, "material": 2}

CH_DIGITS = {
    "零": 0,
    "〇": 0,
    "一": 1,
    "二": 2,
    "两": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
}
CH_UNITS = {"十": 10, "百": 100, "千": 1000}
CHAPTER_RE = re.compile(r"第([零〇一二两三四五六七八九十百千\d]+)(章|讲|节|单元|课|篇)")
GITHUB_HANDLE_RE = re.compile(r"^@([A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))$")


def ystr(value: str) -> str:
    """使用 JSON 双引号字符串安全转义 YAML 标量。"""
    return json.dumps(value, ensure_ascii=False)


def encode_url_path(rel_path: str) -> str:
    return "/".join(quote(seg, safe="") for seg in rel_path.split("/"))


def format_bytes(size: Any) -> str:
    if not isinstance(size, (int, float)) or size <= 0:
        return ""
    if size < 1024:
        return f"{int(size)} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.2f} MB"


def parse_chinese_number(text: str) -> int | None:
    if text.isdigit():
        return int(text)
    total = 0
    current = 0
    seen = False
    for ch in text:
        if ch in CH_DIGITS:
            current = CH_DIGITS[ch]
            seen = True
        elif ch in CH_UNITS:
            total += (current or 1) * CH_UNITS[ch]
            current = 0
            seen = True
        else:
            return None
    return (total + current) if seen else None


def natural_sort_key(text: str) -> list[tuple[int, str | int]]:
    def replace_chapter(match: re.Match[str]) -> str:
        num = parse_chinese_number(match.group(1))
        if num is None:
            return match.group(0)
        return f"第{num:05d}{match.group(2)}"

    normalized = CHAPTER_RE.sub(replace_chapter, text)
    parts: list[tuple[int, str | int]] = []
    for seg in re.split(r"(\d+)", normalized):
        if not seg:
            continue
        if seg.isdigit():
            parts.append((0, int(seg)))
        else:
            parts.append((1, seg.lower()))
    return parts


def display_filename(resource: dict[str, Any]) -> str:
    rel_path = resource.get("path")
    if isinstance(rel_path, str) and rel_path:
        return rel_path.rsplit("/", 1)[-1]
    return str(resource.get("title") or "未命名文件")


def render_contributors_md(index_doc: dict[str, Any]) -> list[str]:
    contributors = index_doc.get("contributors") or []
    repo = index_doc.get("repo") or {}
    homepage = str(repo.get("homepage") or "").rstrip("/")

    gh_handles: list[str] = []
    plain_names: list[str] = []
    for raw in contributors:
        name = str(raw or "").strip()
        if not name:
            continue
        if GITHUB_HANDLE_RE.match(name):
            gh_handles.append(name)
        else:
            plain_names.append(name)

    lines: list[str] = ["## 贡献者", ""]
    if not gh_handles and not plain_names:
        lines.append("虚位以待，欢迎投稿补全。")
        return lines

    lines.append("感谢所有为本项目做出贡献的朋友们！")
    lines.append("")
    if gh_handles:
        if homepage:
            lines.append(
                f'<a href="{homepage}/graphs/contributors">'
                f'<img src="/contributors.svg" alt="贡献者头像墙" /></a>'
            )
        else:
            lines.append('<img src="/contributors.svg" alt="贡献者头像墙" />')
        lines.append("")
        lines.append(" · ".join(gh_handles))
    if plain_names:
        lines.append("")
        prefix = "其他署名贡献者：" if gh_handles else ""
        lines.append(prefix + " · ".join(plain_names))
    return lines


def render_home_md(index_doc: dict[str, Any]) -> str:
    repo = index_doc.get("repo") or {}
    stats = index_doc.get("stats") or {}
    courses = index_doc.get("courses") or []

    school = str(repo.get("school") or "上海理工大学")
    title = f"{school}课程攻略共享计划"
    desc = str(repo.get("description") or "")
    contribute_url = str(repo.get("contributeUrl") or "")
    takedown_url = str(repo.get("takedownUrl") or "")
    homepage = str(repo.get("homepage") or "")

    lines: list[str] = [
        f"# {title}",
        "",
        desc,
        "",
        f"当前共收录 **{stats.get('courseCount', 0)}** 门课程、**{stats.get('resourceCount', 0)}** 份资料。",
        "",
    ]

    actions: list[str] = []
    if contribute_url:
        actions.append(f"[提交资料]({contribute_url})")
    if takedown_url:
        actions.append(f"[版权或隐私撤稿]({takedown_url})")
    if homepage:
        actions.append(f"[GitHub 仓库]({homepage})")
    if actions:
        lines.append(" · ".join(actions))
        lines.append("")

    lines.extend(
        [
            "## 课程目录",
            "",
            "| 课程 | 资料数 |",
            "| :--- | :---: |",
        ]
    )
    for course in courses:
        c_name = str(course["name"])
        c_dir = str(course["dirPath"])
        c_count = int(course.get("resourceCount") or 0)
        encoded = encode_url_path(f"courses/{c_dir}.md")
        lines.append(f"| [{c_name}]({encoded}) | {c_count} |")

    lines.extend(["", *render_contributors_md(index_doc), ""])
    return "\n".join(lines)


def render_file_list_md(course: dict[str, Any], contribute_url: str) -> list[str]:
    resources = course.get("resources") or []
    lines: list[str] = ["## 文件列表", ""]
    if not resources:
        if contribute_url:
            lines.append(f"暂缺资料，[欢迎通过表单投稿补全]({contribute_url})。")
        else:
            lines.append("暂缺资料，欢迎投稿补全。")
        return lines

    by_kind: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for res in resources:
        kind = str(res.get("kind") or "material")
        group = str(res.get("group") or "")
        by_kind.setdefault(kind, {}).setdefault(group, []).append(res)

    for kind in sorted(by_kind.keys(), key=lambda k: KIND_ORDER.get(k, 99)):
        groups = by_kind[kind]
        kind_total = sum(len(v) for v in groups.values())
        kind_label = KIND_LABELS.get(kind, kind)
        lines.append(f"- **{kind_label}** ({kind_total})")

        for group_name, items in groups.items():
            sorted_items = sorted(items, key=lambda r: natural_sort_key(display_filename(r)))
            if group_name:
                lines.append(f"    - {group_name} ({len(sorted_items)})")
                indent = "        "
            else:
                indent = "    "

            for res in sorted_items:
                label = display_filename(res).replace("[", r"\[").replace("]", r"\]")
                if res.get("url"):
                    href = str(res["url"])
                else:
                    href = "/files/" + encode_url_path(str(res["path"]))

                meta_parts: list[str] = []
                size_str = format_bytes(res.get("size"))
                if size_str:
                    meta_parts.append(size_str)
                contributor = str(res.get("contributor") or "").strip()
                if contributor:
                    meta_parts.append(contributor)
                meta_suffix = f" ({' · '.join(meta_parts)})" if meta_parts else ""
                lines.append(f"{indent}- [{label}]({href}){meta_suffix}")

    return lines


def render_course_md(course: dict[str, Any], repo: dict[str, Any]) -> str:
    name = str(course["name"])
    count = int(course.get("resourceCount") or 0)
    updated_at = str(course.get("updatedAt") or "")[:10]
    readme_rel = str(course.get("readmePath") or "")
    homepage = str(repo.get("homepage") or "").rstrip("/")
    contribute_url = str(repo.get("contributeUrl") or "")

    raw_readme = ""
    if readme_rel:
        readme_file = COURSES_DIR / readme_rel
        if readme_file.is_file():
            raw_readme = readme_file.read_text(encoding="utf-8").strip()

    # 去掉行尾空白避免代码块出现无意义的横向滚动条
    cleaned_lines = [line.rstrip(" \t") for line in raw_readme.splitlines()]
    body = "\n".join(cleaned_lines).strip()

    meta_parts = [f"{count} 份资料"]
    if updated_at:
        meta_parts.append(f"更新于 {updated_at}")
    if homepage and readme_rel:
        edit_url = f"{homepage}/blob/main/courses/{encode_url_path(readme_rel)}"
        meta_parts.append(f"[在 GitHub 上编辑 README]({edit_url})")
    meta_line = f"<small>{' · '.join(meta_parts)}</small>"

    # 保留原始 README 正文，若没有一级标题则自动补齐；并在标题下插入轻量元信息行
    has_h1 = bool(re.match(r"^#\s+", body))
    if has_h1:
        parts = body.splitlines()
        title_line = parts[0]
        rest = "\n".join(parts[1:]).strip()
        header_block = [title_line, "", meta_line]
    else:
        rest = body
        header_block = [f"# {name}", "", meta_line]

    # 检测 README 是否只有标题没有正文
    body_without_headings = re.sub(r"^#.*$", "", rest, flags=re.MULTILINE).strip()
    if rest:
        content_block = [rest]
    elif not body_without_headings:
        if contribute_url:
            content_block = [f"*这门课暂无攻略或说明，[点击补充投稿]({contribute_url})。*"]
        else:
            content_block = ["*这门课暂无攻略或说明。*"]
    else:
        content_block = []

    out: list[str] = [
        *header_block,
        "",
        *content_block,
        "",
        *render_file_list_md(course, contribute_url),
        "",
    ]
    return "\n".join(out)


def render_mkdocs_yml(index_doc: dict[str, Any]) -> str:
    repo = index_doc.get("repo") or {}
    courses = index_doc.get("courses") or []

    school = str(repo.get("school") or "上海理工大学")
    site_name = f"{school}课程攻略共享计划"
    site_description = str(repo.get("description") or "")
    site_url = str(repo.get("webUrl") or "https://icicles.sawayaka516.top").rstrip("/") + "/"
    homepage = str(repo.get("homepage") or "")
    repo_name = homepage.replace("https://github.com/", "").strip("/") if "github.com/" in homepage else ""

    with_files = [c for c in courses if int(c.get("resourceCount") or 0) > 0]
    empty_courses = [c for c in courses if int(c.get("resourceCount") or 0) == 0]

    nav_lines: list[str] = [f"  - {ystr('首页')}: {ystr('index.md')}"]
    if with_files:
        nav_lines.append(f"  - {ystr('已收录资料')}:")
        for c in with_files:
            nav_lines.append(f"      - {ystr(c['name'])}: {ystr('courses/' + c['dirPath'] + '.md')}")
    if empty_courses:
        nav_lines.append(f"  - {ystr('待补全')}:")
        for c in empty_courses:
            nav_lines.append(f"      - {ystr(c['name'])}: {ystr('courses/' + c['dirPath'] + '.md')}")

    extra_css = "extra:\n  generator: false\n"
    if homepage:
        copyright_text = f'© {school}课程攻略共享计划 · <a href="{homepage}" target="_blank" rel="noopener noreferrer">GitHub</a>'
    else:
        copyright_text = f"© {school}课程攻略共享计划"

    yml_lines = [
        f"site_name: {ystr(site_name)}",
        f"site_description: {ystr(site_description)}",
        f"site_url: {ystr(site_url)}",
        f"docs_dir: {ystr('docs')}",
        f"site_dir: {ystr('site')}",
    ]
    if homepage:
        yml_lines.append(f"repo_url: {ystr(homepage)}")
    if repo_name:
        yml_lines.append(f"repo_name: {ystr(repo_name)}")

    yml_lines.extend(
        [
            f"copyright: {ystr(copyright_text)}",
            "theme:",
            "  name: material",
            "  language: zh",
            "  features:",
            "    - navigation.sections",
            "    - navigation.footer",
            "    - navigation.top",
            "    - search.suggest",
            "    - search.highlight",
            "    - content.code.copy",
            "  palette:",
            "    - media: '(prefers-color-scheme: light)'",
            "      scheme: default",
            "      primary: indigo",
            "      accent: indigo",
            "      toggle:",
            "        icon: material/weather-night",
            "        name: 切换到深色模式",
            "    - media: '(prefers-color-scheme: dark)'",
            "      scheme: slate",
            "      primary: indigo",
            "      accent: indigo",
            "      toggle:",
            "        icon: material/weather-sunny",
            "        name: 切换到浅色模式",
            "plugins:",
            "  - search:",
            "      lang:",
            "        - zh",
            "        - en",
            "markdown_extensions:",
            "  - tables",
            "  - admonition",
            "  - fenced_code",
            "  - toc:",
            "      permalink: true",
            extra_css.rstrip(),
            "nav:",
            *nav_lines,
            "",
        ]
    )
    return "\n".join(yml_lines)


def prepare_build_dir(index_doc: dict[str, Any]) -> Path:
    if BUILD_DIR.exists():
        shutil.rmtree(BUILD_DIR)
    docs_dir = BUILD_DIR / "docs"
    courses_out = docs_dir / "courses"
    courses_out.mkdir(parents=True, exist_ok=True)

    (docs_dir / "index.md").write_text(render_home_md(index_doc), encoding="utf-8")

    repo = index_doc.get("repo") or {}
    for course in index_doc.get("courses") or []:
        c_dir = str(course["dirPath"])
        md_path = courses_out / f"{c_dir}.md"
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(render_course_md(course, repo), encoding="utf-8")

    (BUILD_DIR / "mkdocs.yml").write_text(render_mkdocs_yml(index_doc), encoding="utf-8")
    return BUILD_DIR


def merge_site_into_dist(site_dir: Path) -> None:
    # 清理上次站点生成产物，但保留 index.json / contributors.svg / _headers / files/
    for item in DIST_DIR.iterdir():
        if item.name in RESERVED_DIST_NAMES:
            continue
        if item.is_dir():
            shutil.rmtree(item)
        else:
            item.unlink()

    for item in site_dir.iterdir():
        if item.name in RESERVED_DIST_NAMES:
            continue
        dst = DIST_DIR / item.name
        if item.is_dir():
            shutil.copytree(item, dst)
        else:
            shutil.copy2(item, dst)


def main() -> int:
    if not INDEX_JSON.is_file():
        print(f"未找到 {INDEX_JSON}，请先运行 `python scripts/build_index.py`。", file=sys.stderr)
        return 1

    index_doc = json.loads(INDEX_JSON.read_text(encoding="utf-8"))
    build_dir = prepare_build_dir(index_doc)
    site_dir = build_dir / "site"

    zensical_bin = shutil.which("zensical")
    if zensical_bin:
        cmd = [zensical_bin, "build", "--clean", "--config-file", str(build_dir / "mkdocs.yml")]
    else:
        cmd = [
            sys.executable,
            "-m",
            "zensical",
            "build",
            "--clean",
            "--config-file",
            str(build_dir / "mkdocs.yml"),
        ]
    result = subprocess.run(cmd, cwd=build_dir)
    if result.returncode != 0:
        print("Zensical 构建失败，请确认已安装 `requirements-site.txt`。", file=sys.stderr)
        return result.returncode

    merge_site_into_dist(site_dir)
    print(f"已生成 Zensical 静态站点并合并至：{DIST_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
