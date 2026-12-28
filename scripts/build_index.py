#!/usr/bin/env python3
"""usst-icicles 索引构建与校验工具（仅依赖 Python 标准库）。

用法：
  python scripts/build_index.py --check           # 仅校验仓库规范与文件限制（CI PR 检查）
  python scripts/build_index.py                   # 校验并构建 dist/index.json 与 dist/files/
  python scripts/build_index.py --update-readme   # 构建并同步更新 README.md 致谢区
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
REPO_JSON = ROOT / "repo.json"
COURSES_DIR = ROOT / "courses"
DIST_DIR = ROOT / "dist"
README_PATH = ROOT / "README.md"

DEFAULT_TERM_PATTERN = r"(?:20\d{2}(?:春(?:-短)?|秋(?:-短)?|未知)|未知)"
DEFAULT_PAPER_NAMING_RE = (
    r"^((?:20\d{2}(?:春(?:-短)?|秋(?:-短)?|未知)|未知))"
    r"-(期中|期末|通用)-(真题|回忆版|模拟)(?:-([^/]+))?$"
)
DEFAULT_SLIDES_NAMING_RE = (
    r"^((?:20\d{2}(?:春(?:-短)?|秋(?:-短)?|未知)|未知))(?:-([^/]+))?$"
)

TERM_INLINE_RE = re.compile(r"(20\d{2})(春(?:-短)?|秋(?:-短)?|未知)")

KIND_DIR_MAP: dict[str, str] = {
    "试卷": "paper",
    "课件": "slides",
    "资料": "material",
}

KIND_ORDER: dict[str, int] = {
    "paper": 0,
    "slides": 1,
    "material": 2,
}

ALLOWED_KINDS = set(KIND_DIR_MAP.values())
ALLOWED_ORIGINS = {"original", "community_archive", "external"}
ALLOWED_RESOURCE_TYPES = {
    "markdown",
    "pdf",
    "docx",
    "pptx",
    "xlsx",
    "image",
    "archive",
    "text",
    "link",
    "other",
}

IGNORED_FILENAMES = {
    ".gitkeep",
    ".DS_Store",
    "Thumbs.db",
    "desktop.ini",
}

FORBIDDEN_EXTENSIONS = {
    ".exe",
    ".msi",
    ".bat",
    ".cmd",
    ".ps1",
    ".apk",
    ".dmg",
    ".dll",
    ".scr",
    ".vbs",
    ".com",
    ".pif",
}

EXT_TYPE_MAP: dict[str, str] = {
    ".md": "markdown",
    ".markdown": "markdown",
    ".pdf": "pdf",
    ".doc": "docx",
    ".docx": "docx",
    ".ppt": "pptx",
    ".pptx": "pptx",
    ".xls": "xlsx",
    ".xlsx": "xlsx",
    ".csv": "xlsx",
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".webp": "image",
    ".gif": "image",
    ".bmp": "image",
    ".zip": "archive",
    ".7z": "archive",
    ".rar": "archive",
    ".tar": "archive",
    ".gz": "archive",
    ".txt": "text",
    ".tex": "text",
    ".json": "text",
}

AUTO_TAG_KEYWORDS = ("期中", "期末", "通用", "真题", "回忆版", "模拟", "含答案", "答案", "速查", "公式", "笔记")

README_START = "<!-- COURSE_INDEX:START -->"
README_END = "<!-- COURSE_INDEX:END -->"
CONTRIB_START = "<!-- CONTRIBUTORS:START -->"
CONTRIB_END = "<!-- CONTRIBUTORS:END -->"

GITHUB_HANDLE_RE = re.compile(r"^@([A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))$")
ANONYMOUS_NAMES = {"匿名", "匿名同学", "anonymous", "anon"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def git_last_modified_iso(path: Path) -> str:
    try:
        rel = path.relative_to(ROOT).as_posix()
        out = subprocess.check_output(
            ["git", "log", "-1", "--format=%cI", "--", rel],
            cwd=ROOT,
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        if out:
            return out
    except Exception:
        pass
    mtime = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
    return mtime.strftime("%Y-%m-%dT%H:%M:%SZ")


def infer_file_type(path: Path) -> str:
    return EXT_TYPE_MAP.get(path.suffix.lower(), "other")


def extract_term_loose(text: str) -> str | None:
    m = TERM_INLINE_RE.search(text)
    if m:
        return f"{m.group(1)}{m.group(2)}"
    if text == "未知" or text.startswith("未知-"):
        return "未知"
    return None


def infer_tags(stem: str, group_path: str | None = None) -> list[str]:
    tag_source = f"{group_path}/{stem}" if group_path else stem
    tags = [kw for kw in AUTO_TAG_KEYWORDS if kw in tag_source]
    if "含答案" in tags and "答案" in tags:
        tags.remove("答案")
    return tags


def term_sort_key(term: str | None) -> tuple[int, int]:
    """返回越大越新的排序键（未知或无学期返回 (0, 0) 排在有年份条目之后）。"""
    if not term or term == "未知":
        return (0, 0)
    m = TERM_INLINE_RE.search(term)
    if not m:
        return (0, 0)
    year = int(m.group(1))
    season_rank = {
        "未知": 0,
        "春": 1,
        "春-短": 2,
        "秋": 3,
        "秋-短": 4,
    }.get(m.group(2), 0)
    return (year, season_rank)


def is_public_contributor(name: str | None) -> bool:
    if not name:
        return False
    cleaned = name.strip()
    return bool(cleaned) and cleaned.lower() not in ANONYMOUS_NAMES


def resolve_file_meta(
    file_meta_map: dict[str, dict[str, Any]],
    rel_in_course: str,
) -> dict[str, Any]:
    """合并作用于该文件的所有 fileMeta（支持目录前缀级配置 + 单文件级覆盖）。"""
    parts = rel_in_course.split("/")
    merged: dict[str, Any] = {}
    for i in range(1, len(parts) + 1):
        prefix = "/".join(parts[:i])
        entry = file_meta_map.get(prefix)
        if not entry:
            continue
        for k, v in entry.items():
            if k == "tags" and isinstance(v, list) and isinstance(merged.get("tags"), list):
                merged["tags"] = list(dict.fromkeys([*merged["tags"], *v]))
            else:
                merged[k] = v
    return merged


def fetch_github_repo_contributors() -> list[str]:
    """在 GitHub Actions 环境自动补充拉取仓库 PR/commit 贡献者（自动跳过 bot）。"""
    repo_slug = os.environ.get("GITHUB_REPOSITORY", "").strip()
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not repo_slug or not token:
        return []
    url = f"https://api.github.com/repos/{repo_slug}/contributors?per_page=100"
    req = Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "User-Agent": "usst-icicles-builder",
        },
    )
    try:
        with urlopen(req, timeout=10) as resp:
            items = json.loads(resp.read().decode("utf-8"))
        if not isinstance(items, list):
            return []
        handles: list[str] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            if item.get("type") == "Bot":
                continue
            login = str(item.get("login") or "").strip()
            if login and not login.endswith("[bot]"):
                handles.append(f"@{login}")
        return handles
    except Exception as exc:
        print(f"[warn] 拉取 GitHub 仓库贡献者失败，已忽略: {exc}", file=sys.stderr)
        return []


def fetch_avatar_data_uri(handle: str) -> str | None:
    url = f"https://github.com/{quote(handle)}.png?size=96"
    req = Request(url, headers={"User-Agent": "usst-icicles-builder"})
    try:
        with urlopen(req, timeout=10) as resp:
            data = resp.read()
            ctype = (resp.headers.get("Content-Type") or "image/png").split(";")[0].strip()
            if not data or not ctype.startswith("image/"):
                return None
            b64 = base64.b64encode(data).decode("ascii")
            return f"data:{ctype};base64,{b64}"
    except Exception as exc:
        print(f"[warn] 拉取 @{handle} 头像失败，改用首字母占位: {exc}", file=sys.stderr)
        return None


def build_contributors_svg(handles: list[str], columns: int = 12) -> str:
    """生成 1:1 复刻 contrib.rocks 风格的 12 列圆形细边框头像墙 SVG。"""
    size = 64
    gap = 6
    pad = 4
    r = size / 2 - 0.5

    if not handles:
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1" '
            'viewBox="0 0 1 1"></svg>\n'
        )

    cols = min(len(handles), columns)
    rows = (len(handles) + columns - 1) // columns
    width = cols * size + (cols - 1) * gap + pad * 2
    height = rows * size + (rows - 1) * gap + pad * 2

    defs: list[str] = []
    body: list[str] = []

    for idx, handle in enumerate(handles):
        row = idx // columns
        col = idx % columns
        x = pad + col * (size + gap)
        y = pad + row * (size + gap)
        cx = x + size / 2
        cy = y + size / 2
        esc_handle = html.escape(handle)

        defs.append(
            f'    <clipPath id="avatar-clip-{idx}">'
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" />'
            f"</clipPath>"
        )

        data_uri = fetch_avatar_data_uri(handle)
        if data_uri:
            inner = (
                f'<image href="{data_uri}" x="{x}" y="{y}" width="{size}" height="{size}" '
                f'preserveAspectRatio="xMidYMid slice" clip-path="url(#avatar-clip-{idx})" />'
            )
        else:
            initial = html.escape(handle[0].upper())
            inner = (
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="#e6edf3" />'
                f'<text x="{cx:.1f}" y="{cy + 7:.1f}" text-anchor="middle" '
                f'font-family="system-ui, -apple-system, sans-serif" font-size="22" '
                f'font-weight="600" fill="#57606a">{initial}</text>'
            )

        body.append(
            f"  <g>"
            f"<title>@{esc_handle}</title>"
            f"{inner}"
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="none" '
            f'stroke="#c0c8d0" stroke-width="1.2" />'
            f"</g>"
        )

    return "\n".join(
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-label="贡献者头像墙">',
            "  <defs>",
            *defs,
            "  </defs>",
            *body,
            "</svg>",
            "",
        ]
    )


def format_contributors_block(index_doc: dict[str, Any]) -> str:
    """渲染 README 贡献者区块（圆形头像墙 SVG + 非 GitHub 纯昵称文字行）。"""
    contributors = index_doc.get("contributors") or []
    repo = index_doc.get("repo") or {}
    homepage = str(repo.get("homepage") or "https://github.com/extrisha/usst-icicles").rstrip("/")
    web_url = str(repo.get("webUrl") or "https://icicles.sawayaka516.top").rstrip("/")

    github_handles: list[str] = []
    plain_names: list[str] = []
    for raw in contributors:
        name = str(raw).strip()
        m = GITHUB_HANDLE_RE.match(name)
        if m:
            github_handles.append(m.group(1))
        elif name:
            plain_names.append(name)

    parts: list[str] = [CONTRIB_START, "感谢所有为本项目做出贡献的朋友们！"]
    if github_handles:
        parts.append("")
        parts.append(f'<a href="{homepage}/graphs/contributors">')
        parts.append(f'  <img src="{web_url}/contributors.svg" alt="贡献者" />')
        parts.append("</a>")

    if plain_names:
        prefix = "其他署名贡献者：" if github_handles else ""
        parts.append("")
        parts.append(prefix + " · ".join(plain_names))

    parts.append(CONTRIB_END)
    return "\n".join(parts)


def validate_https_url(url: str) -> bool:
    try:
        parsed = urlparse(url.strip())
        return parsed.scheme == "https" and bool(parsed.netloc) and "@" not in parsed.netloc
    except Exception:
        return False


def load_json(path: Path, errors: list[str]) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        errors.append(f"{path.relative_to(ROOT).as_posix()}: JSON 解析失败 ({exc})")
        return None
    if not isinstance(data, dict):
        errors.append(f"{path.relative_to(ROOT).as_posix()}: 根节点必须为 JSON 对象")
        return None
    return data


def ensure_str_list(value: Any, field: str, ctx: str, errors: list[str]) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(x, str) and x.strip() for x in value):
        errors.append(f"{ctx}: `{field}` 必须为非空字符串数组")
        return []
    seen: set[str] = set()
    out: list[str] = []
    for item in value:
        cleaned = item.strip()
        if cleaned not in seen:
            seen.add(cleaned)
            out.append(cleaned)
    return out


def build_index() -> tuple[dict[str, Any] | None, list[Path], list[str]]:
    errors: list[str] = []
    copied_files: list[Path] = []

    repo = load_json(REPO_JSON, errors)
    if repo is None:
        return None, copied_files, errors

    max_file_bytes = int(repo.get("maxRepoFileBytes") or 15 * 1024 * 1024)

    rules_cfg = repo.get("rules") if isinstance(repo.get("rules"), dict) else {}
    required_subdirs = ensure_str_list(
        rules_cfg.get("requiredCourseSubdirs") or ["试卷", "课件", "资料"],
        "rules.requiredCourseSubdirs",
        "repo.json",
        errors,
    )
    require_readme = rules_cfg.get("requireCourseReadme", True) is True
    paper_naming_re = re.compile(str(rules_cfg.get("paperNamingPattern") or DEFAULT_PAPER_NAMING_RE))
    slides_naming_re = re.compile(str(rules_cfg.get("slidesNamingPattern") or DEFAULT_SLIDES_NAMING_RE))

    licenses_cfg = repo.get("licenses") if isinstance(repo.get("licenses"), dict) else {}
    default_original_license = str(licenses_cfg.get("originalContent") or "CC-BY-NC-SA-4.0")
    default_archive_license = str(licenses_cfg.get("communityArchive") or "all-rights-reserved-by-author")
    extra_contributors = ensure_str_list(repo.get("extraContributors"), "extraContributors", "repo.json", errors)

    if not COURSES_DIR.exists():
        errors.append("缺少 courses/ 目录")
        return None, copied_files, errors

    courses_out: list[dict[str, Any]] = []
    seen_course_ids: set[str] = set()
    all_contributors: list[str] = []
    seen_all_contributors: set[str] = set()

    def record_global_contributor(name: str | None) -> None:
        if not is_public_contributor(name):
            return
        assert name is not None
        cleaned = name.strip()
        key = cleaned.lower() if cleaned.startswith("@") else cleaned
        if key not in seen_all_contributors:
            seen_all_contributors.add(key)
            all_contributors.append(cleaned)

    for name in extra_contributors:
        record_global_contributor(name)

    for course_dir in sorted(COURSES_DIR.iterdir(), key=lambda p: p.name):
        if course_dir.name in IGNORED_FILENAMES:
            continue
        if not course_dir.is_dir():
            errors.append(f"courses/{course_dir.name}: courses/ 根目录下只能包含课程文件夹")
            continue

        course_rel = course_dir.relative_to(COURSES_DIR).as_posix()
        meta_path = course_dir / "course.json"
        if not meta_path.is_file():
            errors.append(f"courses/{course_rel}: 缺少 course.json（courses/ 为单层结构，请勿再套分类或学院目录）")
            continue

        meta = load_json(meta_path, errors)
        if meta is None:
            continue

        ctx = f"courses/{course_rel}/course.json"
        course_name = str(meta.get("name") or "").strip()
        if not course_name:
            errors.append(f"{ctx}: 缺少非空 `name` 字段")
            continue

        # `id` 可选，默认直接使用课程目录名（简洁且零心智负担）
        course_id = str(meta.get("id") or course_dir.name).strip()
        if not course_id or "/" in course_id or "\\" in course_id:
            errors.append(f"{ctx}: `id` 无效 ({course_id!r})")
            continue
        if course_id in seen_course_ids:
            errors.append(f"{ctx}: 课程 id 重复 ({course_id})")
            continue
        seen_course_ids.add(course_id)

        aliases = ensure_str_list(meta.get("aliases"), "aliases", ctx, errors)

        raw_file_meta = meta.get("fileMeta")
        file_meta_map: dict[str, dict[str, Any]] = {}
        if raw_file_meta is not None:
            if not isinstance(raw_file_meta, dict):
                errors.append(f"{ctx}: `fileMeta` 必须为对象（相对路径 -> 元数据）")
            else:
                for k, v in raw_file_meta.items():
                    if not isinstance(k, str) or not isinstance(v, dict):
                        errors.append(f"{ctx}: `fileMeta[{k!r}]` 格式无效")
                        continue
                    norm_key = k.replace("\\", "/").strip("/")
                    top_seg = norm_key.split("/", 1)[0]
                    if top_seg not in KIND_DIR_MAP:
                        errors.append(
                            f"{ctx}: `fileMeta[{k!r}]` 路径必须位于 试卷/、课件/ 或 资料/ 下"
                        )
                        continue
                    file_meta_map[norm_key] = v

        readme_file = course_dir / "README.md"
        readme_path: str | None = None
        if readme_file.is_file():
            readme_path = readme_file.relative_to(COURSES_DIR).as_posix()
            copied_files.append(readme_file)
        elif require_readme:
            errors.append(f"courses/{course_rel}: 缺少必填的 README.md")

        for req_dir in required_subdirs:
            if not (course_dir / req_dir).is_dir():
                errors.append(
                    f"courses/{course_rel}: 缺少固定子目录 `{req_dir}/`（空目录请放 .gitkeep）"
                )

        resources: list[dict[str, Any]] = []
        latest_updated = git_last_modified_iso(meta_path)
        if readme_file.is_file():
            latest_updated = max(latest_updated, git_last_modified_iso(readme_file))

        for child in sorted(course_dir.iterdir(), key=lambda p: p.name):
            if child.name in IGNORED_FILENAMES or child.name in {"course.json", "README.md"}:
                continue
            if child.is_file():
                errors.append(
                    f"{child.relative_to(ROOT).as_posix()}: 课程根目录下仅允许放 course.json 与 README.md，其余文件请放入 试卷/、课件/ 或 资料/"
                )
                continue
            if child.name not in KIND_DIR_MAP:
                errors.append(
                    f"{child.relative_to(ROOT).as_posix()}: 不支持的子目录名（仅允许 试卷/、课件/、资料/）"
                )
                continue

            kind = KIND_DIR_MAP[child.name]

            # 强校验 `试卷/` 与 `课件/` 下的一级条目（单文件与合集子目录统一规则）
            for sub_entry in sorted(child.iterdir(), key=lambda p: p.name):
                if sub_entry.name in IGNORED_FILENAMES:
                    continue
                sub_rel = sub_entry.relative_to(ROOT).as_posix()
                token = sub_entry.name if sub_entry.is_dir() else sub_entry.stem
                if kind == "paper":
                    if not paper_naming_re.match(token):
                        errors.append(
                            f"{sub_rel}: 试卷目录/文件名须符合 `{{YYYY}}{{春|春-短|秋|秋-短|未知}}|未知-{{期中|期末|通用}}-{{真题|回忆版|模拟}}[-说明]`（如 `2026秋-期末-模拟` 或 `未知-期末-真题`）"
                        )
                elif kind == "slides":
                    if not slides_naming_re.match(token):
                        errors.append(
                            f"{sub_rel}: 课件目录/文件名须符合 `{{YYYY}}{{春|春-短|秋|秋-短|未知}}|未知[-教师][-说明]`（如 `2026秋-张老师` 或 `未知-课程组`）"
                        )

            for file_path in sorted(child.rglob("*"), key=lambda p: p.as_posix()):
                if file_path.is_dir() or file_path.name in IGNORED_FILENAMES:
                    continue
                ext = file_path.suffix.lower()
                rel_in_repo = file_path.relative_to(ROOT).as_posix()
                if ext in FORBIDDEN_EXTENSIONS:
                    errors.append(f"{rel_in_repo}: 禁止收录可执行文件或安装包 ({ext})")
                    continue
                size = file_path.stat().st_size
                if size == 0:
                    errors.append(f"{rel_in_repo}: 不允许提交空文件")
                    continue
                if size > max_file_bytes:
                    limit_mb = max_file_bytes / (1024 * 1024)
                    size_mb = size / (1024 * 1024)
                    errors.append(
                        f"{rel_in_repo}: 文件体积 {size_mb:.2f} MB 超过 {limit_mb:.0f} MB 上限，请改用 GitHub Releases 并登记到 course.json 的 externalResources"
                    )
                    continue

                rel_in_course = file_path.relative_to(course_dir).as_posix()
                rel_in_courses = file_path.relative_to(COURSES_DIR).as_posix()
                rel_group = file_path.relative_to(child).parent.as_posix()
                inferred_group = None if rel_group in ("", ".") else rel_group
                override = resolve_file_meta(file_meta_map, rel_in_course)

                res_type = infer_file_type(file_path)
                auto_tags = infer_tags(file_path.stem, inferred_group)

                auto_term: str | None = None
                paper_stage: str | None = None
                paper_type: str | None = None
                top_token = inferred_group.split("/", 1)[0] if inferred_group else file_path.stem

                if kind == "paper":
                    m_paper = paper_naming_re.match(top_token)
                    if m_paper:
                        auto_term = m_paper.group(1)
                        paper_stage = m_paper.group(2)
                        paper_type = m_paper.group(3)
                elif kind == "slides":
                    m_slides = slides_naming_re.match(top_token)
                    if m_slides:
                        auto_term = m_slides.group(1)
                else:
                    auto_term = extract_term_loose(file_path.stem) or (
                        extract_term_loose(top_token) if inferred_group else None
                    )

                title = str(override.get("title") or file_path.stem).strip()
                term = str(override.get("term") or auto_term or "").strip() or None
                group = str(override.get("group") or inferred_group or "").strip() or None
                contributor = str(override.get("contributor") or "").strip() or None
                res_summary = str(override.get("summary") or "").strip() or None

                override_tags = ensure_str_list(override.get("tags"), f"fileMeta[{rel_in_course}].tags", ctx, errors)
                merged_tags = list(dict.fromkeys([*auto_tags, *override_tags]))

                default_origin = "original" if res_type == "markdown" else "community_archive"
                origin = str(override.get("origin") or default_origin).strip()
                if origin not in ALLOWED_ORIGINS:
                    errors.append(f"{ctx}: fileMeta[{rel_in_course}].origin 无效 ({origin})")
                    origin = default_origin

                default_license = (
                    default_original_license if origin == "original" else default_archive_license
                )
                license_id = str(override.get("license") or default_license).strip()

                updated_at = git_last_modified_iso(file_path)
                latest_updated = max(latest_updated, updated_at)

                res_item: dict[str, Any] = {
                    "id": f"{course_id}/{rel_in_course}",
                    "title": title,
                    "kind": kind,
                    "type": res_type,
                    "path": rel_in_courses,
                    "size": size,
                    "sha256": sha256_file(file_path),
                    "origin": origin,
                    "license": license_id,
                    "updatedAt": updated_at,
                }
                if term:
                    res_item["term"] = term
                if group:
                    res_item["group"] = group
                if paper_stage:
                    res_item["stage"] = paper_stage
                if paper_type:
                    res_item["paperType"] = paper_type
                if contributor:
                    res_item["contributor"] = contributor
                if merged_tags:
                    res_item["tags"] = merged_tags
                if res_summary:
                    res_item["summary"] = res_summary

                resources.append(res_item)
                copied_files.append(file_path)

        # 合并登记在 course.json 的外部/Release 大文件
        raw_externals = meta.get("externalResources")
        if raw_externals is not None:
            if not isinstance(raw_externals, list):
                errors.append(f"{ctx}: `externalResources` 必须为数组")
            else:
                for idx, ext_item in enumerate(raw_externals):
                    ectx = f"{ctx}: externalResources[{idx}]"
                    if not isinstance(ext_item, dict):
                        errors.append(f"{ectx}: 必须为对象")
                        continue
                    etitle = str(ext_item.get("title") or "").strip()
                    ekind = str(ext_item.get("kind") or "").strip()
                    etype = str(ext_item.get("type") or "").strip()
                    eurl = str(ext_item.get("url") or "").strip()
                    if not etitle:
                        errors.append(f"{ectx}: 缺少 `title`")
                        continue
                    if ekind not in ALLOWED_KINDS:
                        errors.append(f"{ectx}: `kind` 须为 {sorted(ALLOWED_KINDS)} 之一")
                        continue
                    if etype not in ALLOWED_RESOURCE_TYPES:
                        errors.append(f"{ectx}: `type` 无效 ({etype})")
                        continue
                    if not validate_https_url(eurl):
                        errors.append(f"{ectx}: `url` 必须为合法 HTTPS 链接")
                        continue

                    eorigin = str(ext_item.get("origin") or "community_archive").strip()
                    if eorigin not in ALLOWED_ORIGINS:
                        errors.append(f"{ectx}: `origin` 无效 ({eorigin})")
                        continue
                    elicense = str(
                        ext_item.get("license")
                        or (default_original_license if eorigin == "original" else default_archive_license)
                    ).strip()

                    eid = str(ext_item.get("id") or f"{course_id}/ext/{idx + 1}").strip()
                    entry: dict[str, Any] = {
                        "id": eid,
                        "title": etitle,
                        "kind": ekind,
                        "type": etype,
                        "url": eurl,
                        "origin": eorigin,
                        "license": elicense,
                    }
                    if isinstance(ext_item.get("size"), int) and ext_item["size"] > 0:
                        entry["size"] = ext_item["size"]
                    if isinstance(ext_item.get("sha256"), str) and ext_item["sha256"].strip():
                        entry["sha256"] = ext_item["sha256"].strip().lower()
                    if isinstance(ext_item.get("term"), str) and ext_item["term"].strip():
                        entry["term"] = ext_item["term"].strip()
                    if isinstance(ext_item.get("group"), str) and ext_item["group"].strip():
                        entry["group"] = ext_item["group"].strip()
                    if isinstance(ext_item.get("stage"), str) and ext_item["stage"].strip():
                        entry["stage"] = ext_item["stage"].strip()
                    if isinstance(ext_item.get("paperType"), str) and ext_item["paperType"].strip():
                        entry["paperType"] = ext_item["paperType"].strip()
                    if isinstance(ext_item.get("contributor"), str) and ext_item["contributor"].strip():
                        entry["contributor"] = ext_item["contributor"].strip()
                    etags = ensure_str_list(ext_item.get("tags"), "tags", ectx, errors)
                    if etags:
                        entry["tags"] = etags
                    if isinstance(ext_item.get("summary"), str) and ext_item["summary"].strip():
                        entry["summary"] = ext_item["summary"].strip()
                    resources.append(entry)

        resources.sort(
            key=lambda r: (
                KIND_ORDER.get(r["kind"], 99),
                -term_sort_key(r.get("term"))[0],
                -term_sort_key(r.get("term"))[1],
                r.get("group") or "",
                r.get("path") or r.get("url") or r["id"],
            )
        )

        course_contributors: list[str] = []
        seen_course_contributors: set[str] = set()
        for r in resources:
            c_name = r.get("contributor")
            if is_public_contributor(c_name):
                cleaned = c_name.strip()
                if cleaned not in seen_course_contributors:
                    seen_course_contributors.add(cleaned)
                    course_contributors.append(cleaned)
                record_global_contributor(cleaned)

        course_obj: dict[str, Any] = {
            "id": course_id,
            "name": course_name,
            "dirPath": course_rel,
            "aliases": aliases,
            "resourceCount": len(resources),
            "updatedAt": latest_updated,
            "resources": resources,
        }
        if course_contributors:
            course_obj["contributors"] = course_contributors
        if readme_path:
            course_obj["readmePath"] = readme_path

        courses_out.append(course_obj)

    courses_out.sort(key=lambda c: (-c["resourceCount"], c["name"]))

    for gh_handle in fetch_github_repo_contributors():
        record_global_contributor(gh_handle)

    index_doc: dict[str, Any] = {
        "schemaVersion": int(repo.get("schemaVersion") or 1),
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repo": {
            "id": repo.get("id", "usst-icicles"),
            "name": repo.get("name", "usst-icicles"),
            "shortName": repo.get("shortName", "usst-icicles"),
            "description": repo.get("description", ""),
            "school": repo.get("school", ""),
            "homepage": repo.get("homepage", ""),
            "webUrl": repo.get("webUrl", ""),
            "contributeUrl": repo.get("contributeUrl", ""),
            "takedownUrl": repo.get("takedownUrl", ""),
            "indexMirrors": repo.get("indexMirrors", []),
            "fileBaseUrls": repo.get("fileBaseUrls", []),
            "licenses": licenses_cfg,
        },
        "stats": {
            "courseCount": len(courses_out),
            "resourceCount": sum(c["resourceCount"] for c in courses_out),
        },
        "contributors": all_contributors,
        "courses": courses_out,
    }
    return index_doc, copied_files, errors


def write_dist(index_doc: dict[str, Any], copied_files: list[Path]) -> None:
    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
    files_root = DIST_DIR / "files"
    files_root.mkdir(parents=True, exist_ok=True)

    index_path = DIST_DIR / "index.json"
    index_path.write_text(
        json.dumps(index_doc, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    github_handles: list[str] = []
    for raw in index_doc.get("contributors") or []:
        m = GITHUB_HANDLE_RE.match(str(raw).strip())
        if m:
            github_handles.append(m.group(1))
    svg_content = build_contributors_svg(github_handles)
    (DIST_DIR / "contributors.svg").write_text(svg_content, encoding="utf-8")

    for src in copied_files:
        rel = src.relative_to(COURSES_DIR)
        dst = files_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    headers_content = "\n".join(
        [
            "/index.json",
            "  Access-Control-Allow-Origin: *",
            "  Cache-Control: public, max-age=300, stale-while-revalidate=3600",
            "",
            "/contributors.svg",
            "  Content-Type: image/svg+xml; charset=utf-8",
            "  Access-Control-Allow-Origin: *",
            "  Cache-Control: public, max-age=300, stale-while-revalidate=3600",
            "",
            "/files/*",
            "  Access-Control-Allow-Origin: *",
            "  Cache-Control: public, max-age=86400, stale-while-revalidate=604800",
            "",
        ]
    )
    (DIST_DIR / "_headers").write_text(headers_content, encoding="utf-8")


def update_readme(index_doc: dict[str, Any]) -> bool:
    if not README_PATH.is_file():
        return False
    text = README_PATH.read_text(encoding="utf-8")
    updated = text

    if README_START in updated and README_END in updated:
        lines = [
            README_START,
            "| 课程名 | 资料数 | 入口 |",
            "| :--- | :---: | :--- |",
        ]
        for c in index_doc["courses"]:
            encoded_path = quote(f"courses/{c['dirPath']}", safe="/")
            lines.append(
                f"| {c['name']} | {c['resourceCount']} | [查看目录]({encoded_path}) |"
            )
        if not index_doc["courses"]:
            lines.append("| 暂无已收录课程，欢迎投稿 | 0 | - |")
        lines.append(README_END)

        pattern = re.compile(
            re.escape(README_START) + r".*?" + re.escape(README_END),
            flags=re.DOTALL,
        )
        updated = pattern.sub("\n".join(lines), updated, count=1)

    if CONTRIB_START in updated and CONTRIB_END in updated:
        contrib_block = format_contributors_block(index_doc)
        c_pattern = re.compile(
            re.escape(CONTRIB_START) + r".*?" + re.escape(CONTRIB_END),
            flags=re.DOTALL,
        )
        updated = c_pattern.sub(contrib_block, updated, count=1)

    if updated != text:
        README_PATH.write_text(updated, encoding="utf-8")
        return True
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="usst-icicles 索引校验与构建工具")
    parser.add_argument("--check", action="store_true", help="仅执行规范校验，不写入 dist/")
    parser.add_argument("--update-readme", action="store_true", help="同步更新 README.md 自动生成区块")
    args = parser.parse_args()

    index_doc, copied_files, errors = build_index()
    if errors:
        print(f"校验失败，共发现 {len(errors)} 个问题：", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    assert index_doc is not None
    stats = index_doc["stats"]
    print(f"校验通过：共 {stats['courseCount']} 门课程，{stats['resourceCount']} 份资料。")

    if not args.check:
        write_dist(index_doc, copied_files)
        print(f"已生成产物：{DIST_DIR / 'index.json'}（复制静态文件 {len(copied_files)} 个）")

    if args.update_readme:
        changed = update_readme(index_doc)
        print("已更新 README.md。" if changed else "README.md 无需更新。")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
