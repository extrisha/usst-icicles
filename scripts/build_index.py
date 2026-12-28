#!/usr/bin/env python3
"""OpenXam-USST 索引构建与校验工具（仅依赖 Python 标准库）。

用法：
  python scripts/build_index.py --check           # 仅校验仓库规范与文件限制（CI PR 检查）
  python scripts/build_index.py                   # 校验并构建 dist/index.json 与 dist/files/
  python scripts/build_index.py --update-readme   # 构建并同步更新 README.md 课程总表
"""

from __future__ import annotations

import argparse
import hashlib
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

ROOT = Path(__file__).resolve().parent.parent
REPO_JSON = ROOT / "repo.json"
COURSES_DIR = ROOT / "courses"
DIST_DIR = ROOT / "dist"
README_PATH = ROOT / "README.md"

COURSE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,63}$")
TERM_ACADEMIC_RE = re.compile(r"(20\d{2})\s*[-_]\s*(20\d{2})\s*[-_]\s*([123])")
TERM_SEASON_RE = re.compile(r"(20\d{2})\s*[-_\s]?\s*([春夏秋冬])")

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

AUTO_TAG_KEYWORDS = ("期中", "期末", "补考", "重修", "模拟", "回忆版", "含答案", "答案", "样卷", "速查", "公式", "笔记")

README_START = "<!-- COURSE_INDEX:START -->"
README_END = "<!-- COURSE_INDEX:END -->"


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


def extract_term(text: str) -> str | None:
    m_acad = TERM_ACADEMIC_RE.search(text)
    if m_acad:
        return f"{m_acad.group(1)}-{m_acad.group(2)}-{m_acad.group(3)}"
    m_season = TERM_SEASON_RE.search(text)
    if m_season:
        return f"{m_season.group(1)}{m_season.group(2)}"
    return None


def infer_term_and_tags(stem: str, group_path: str | None = None) -> tuple[str | None, list[str]]:
    # 优先从文件名提取学期；文件名未标注时，自动从父子目录名（如 2024秋-张老师）继承
    term = extract_term(stem)
    if not term and group_path:
        term = extract_term(group_path)
    tag_source = f"{group_path}/{stem}" if group_path else stem
    tags = [kw for kw in AUTO_TAG_KEYWORDS if kw in tag_source]
    if "含答案" in tags and "答案" in tags:
        tags.remove("答案")
    return term, tags


def term_sort_key(term: str | None) -> tuple[int, int]:
    """返回越大越新的排序键（无学期返回 (0, 0) 排在有学期条目之后）。"""
    if not term:
        return (0, 0)
    m_acad = TERM_ACADEMIC_RE.search(term)
    if m_acad:
        return (int(m_acad.group(1)), int(m_acad.group(3)))
    m_season = TERM_SEASON_RE.search(term)
    if m_season:
        season_rank = {"春": 1, "夏": 2, "秋": 3, "冬": 4}.get(m_season.group(2), 0)
        return (int(m_season.group(1)), season_rank)
    return (0, 0)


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

    allowed_categories = ensure_str_list(repo.get("allowedCategories"), "allowedCategories", "repo.json", errors)
    colleges = set(ensure_str_list(repo.get("colleges"), "colleges", "repo.json", errors))
    max_file_bytes = int(repo.get("maxRepoFileBytes") or 15 * 1024 * 1024)
    category_rank = {name: i for i, name in enumerate(allowed_categories)}

    licenses_cfg = repo.get("licenses") if isinstance(repo.get("licenses"), dict) else {}
    default_original_license = str(licenses_cfg.get("originalContent") or "CC-BY-NC-SA-4.0")
    default_archive_license = str(licenses_cfg.get("communityArchive") or "all-rights-reserved-by-author")

    if not COURSES_DIR.exists():
        errors.append("缺少 courses/ 目录")
        return None, copied_files, errors

    courses_out: list[dict[str, Any]] = []
    seen_course_ids: set[str] = set()
    used_categories: set[str] = set()

    for cat_entry in sorted(COURSES_DIR.iterdir(), key=lambda p: p.name):
        if cat_entry.name in IGNORED_FILENAMES:
            continue
        if not cat_entry.is_dir():
            errors.append(f"courses/{cat_entry.name}: courses/ 根目录下不允许直接放文件")
            continue
        category = cat_entry.name
        if category not in category_rank:
            errors.append(
                f"courses/{category}: 未在 repo.json 的 allowedCategories 中声明"
            )
            continue

        for course_dir in sorted(cat_entry.iterdir(), key=lambda p: p.name):
            if course_dir.name in IGNORED_FILENAMES:
                continue
            if not course_dir.is_dir():
                errors.append(
                    f"{course_dir.relative_to(ROOT).as_posix()}: 分类目录下只能包含课程文件夹"
                )
                continue

            course_rel = course_dir.relative_to(COURSES_DIR).as_posix()
            meta_path = course_dir / "course.json"
            if not meta_path.is_file():
                errors.append(f"courses/{course_rel}: 缺少 course.json")
                continue

            meta = load_json(meta_path, errors)
            if meta is None:
                continue

            ctx = f"courses/{course_rel}/course.json"
            course_id = str(meta.get("id") or "").strip()
            if not COURSE_ID_RE.match(course_id):
                errors.append(f"{ctx}: `id` 须匹配 ^[a-z0-9][a-z0-9-]{{1,63}}$，当前为 {course_id!r}")
                continue
            if course_id in seen_course_ids:
                errors.append(f"{ctx}: 课程 id 重复 ({course_id})")
                continue
            seen_course_ids.add(course_id)

            course_name = str(meta.get("name") or "").strip()
            if not course_name:
                errors.append(f"{ctx}: 缺少非空 `name` 字段")
                continue

            aliases = ensure_str_list(meta.get("aliases"), "aliases", ctx, errors)
            tags = ensure_str_list(meta.get("tags"), "tags", ctx, errors)

            college = str(meta.get("college") or "").strip()
            if not college and category in colleges:
                college = category
            if college and college not in colleges:
                errors.append(f"{ctx}: `college` ({college}) 不在 repo.json 的 colleges 白名单中")

            exam_format = str(meta.get("examFormat") or "").strip() or None
            summary = str(meta.get("summary") or "").strip() or None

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
                        file_meta_map[k.replace("\\", "/").strip("/")] = v

            readme_file = course_dir / "README.md"
            readme_path: str | None = None
            if readme_file.is_file():
                readme_path = readme_file.relative_to(COURSES_DIR).as_posix()
                copied_files.append(readme_file)

            resources: list[dict[str, Any]] = []
            latest_updated = git_last_modified_iso(meta_path)
            if readme_file.is_file():
                latest_updated = max(latest_updated, git_last_modified_iso(readme_file))

            # 检查课程目录下的直接子项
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
                    override = file_meta_map.get(rel_in_course, {})

                    res_type = infer_file_type(file_path)
                    auto_term, auto_tags = infer_term_and_tags(file_path.stem, inferred_group)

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

            used_categories.add(category)
            course_obj: dict[str, Any] = {
                "id": course_id,
                "name": course_name,
                "category": category,
                "dirPath": course_rel,
                "aliases": aliases,
                "tags": tags,
                "resourceCount": len(resources),
                "updatedAt": latest_updated,
                "resources": resources,
            }
            if college:
                course_obj["college"] = college
            if exam_format:
                course_obj["examFormat"] = exam_format
            if summary:
                course_obj["summary"] = summary
            if readme_path:
                course_obj["readmePath"] = readme_path

            courses_out.append(course_obj)

    courses_out.sort(key=lambda c: (category_rank.get(c["category"], 999), c["id"]))

    ordered_categories = [c for c in allowed_categories if c in used_categories]

    index_doc: dict[str, Any] = {
        "schemaVersion": int(repo.get("schemaVersion") or 1),
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repo": {
            "id": repo.get("id", "openxam-usst"),
            "name": repo.get("name", "OpenXam-USST"),
            "shortName": repo.get("shortName", "OpenXam-USST"),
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
        "categories": ordered_categories,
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

    for src in copied_files:
        rel = src.relative_to(COURSES_DIR)
        dst = files_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    # Cloudflare Pages 响应头：允许跨域与合理缓存
    headers_content = "\n".join(
        [
            "/index.json",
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
    if README_START not in text or README_END not in text:
        return False

    lines = [
        README_START,
        "| 分类 | 课程名 | 资料数 | 入口 |",
        "| :--- | :--- | :---: | :--- |",
    ]
    for c in index_doc["courses"]:
        encoded_path = quote(f"courses/{c['dirPath']}", safe="/")
        lines.append(
            f"| {c['category']} | {c['name']} | {c['resourceCount']} | [查看目录]({encoded_path}) |"
        )
    if not index_doc["courses"]:
        lines.append("| - | 暂无已收录课程，欢迎投稿 | 0 | - |")
    lines.append(README_END)

    pattern = re.compile(
        re.escape(README_START) + r".*?" + re.escape(README_END),
        flags=re.DOTALL,
    )
    updated = pattern.sub("\n".join(lines), text, count=1)
    if updated != text:
        README_PATH.write_text(updated, encoding="utf-8")
        return True
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="OpenXam-USST 索引校验与构建工具")
    parser.add_argument("--check", action="store_true", help="仅执行规范校验，不写入 dist/")
    parser.add_argument("--update-readme", action="store_true", help="同步更新 README.md 中的课程索引表")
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
        print("已更新 README.md 课程索引表。" if changed else "README.md 课程索引表无需更新。")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
