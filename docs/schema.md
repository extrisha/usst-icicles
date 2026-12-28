# OpenXam 数据协议规范（Schema v1）

本文档定义 `OpenXam-USST` 的 `course.json` 输入规范与 CI 生成的 `index.json` 输出规范，供后续 `web/` 网页版与「理堂」`plugin/` 扩展对接，也方便其他学院/班级按同一规范搭建自定义资料源。

---

## 1. `course.json`（每门课程目录必填）

路径：`courses/<分类>/<课程名>/course.json`

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `id` | `string` | 是 | 全局唯一 slug，匹配 `^[a-z0-9][a-z0-9-]{1,63}$`，用于插件收藏与稳定定位 |
| `name` | `string` | 是 | 标准课程名（建议与教务系统一致，如 `概率论与数理统计B`） |
| `aliases` | `string[]` | 否 | 常见别名/简称（如 `["概率统计B", "概率B"]`），用于搜索与和理堂课表归一化匹配 |
| `college` | `string` | 否 | 教务开课学院（须在 `repo.json` 的 `colleges` 中）；当目录本身就在学院分类下时自动推断 |
| `tags` | `string[]` | 否 | 课程标签（如 `["大一必修", "公共数学"]`） |
| `examFormat` | `string` | 否 | 考试形式摘要（如 `闭卷`、`半开卷（限一页A4）`、`开卷`） |
| `summary` | `string` | 否 | 一句话课程考试简介 |
| `fileMeta` | `object` | 否 | 按课程内相对路径覆盖单文件元数据（如 `"试卷/2024秋-期末.pdf": { "contributor": "...", "origin": "community_archive" }`） |
| `externalResources` | `array` | 否 | 登记超大文件（GitHub Releases 资产）或合规外部链接 |

---

## 2. `index.json`（客户端消费的静态索引）

构建脚本 `scripts/build_index.py` 会将整个仓库编译为单文件 `dist/index.json`：

```json
{
  "schemaVersion": 1,
  "generatedAt": "2026-12-27T16:00:00Z",
  "repo": {
    "id": "openxam-usst",
    "name": "OpenXam-USST 上理复习资料库",
    "indexMirrors": ["..."],
    "fileBaseUrls": [
      "https://openxam.sawayaka516.top/files/",
      "https://raw.githubusercontent.com/extrisha/OpenXam-USST/main/courses/",
      "https://gh-proxy.com/https://raw.githubusercontent.com/extrisha/OpenXam-USST/main/courses/"
    ]
  },
  "stats": {
    "courseCount": 1,
    "resourceCount": 1
  },
  "categories": ["公共基础"],
  "courses": [
    {
      "id": "math-probability-b",
      "name": "概率论与数理统计B",
      "category": "公共基础",
      "college": "理学院",
      "dirPath": "公共基础/概率论与数理统计B",
      "aliases": ["概率统计B", "概率B", "概率论B", "概率论与数理统计"],
      "tags": ["公共必修", "公共数学"],
      "examFormat": "闭卷",
      "readmePath": "公共基础/概率论与数理统计B/README.md",
      "resourceCount": 10,
      "updatedAt": "2026-12-28T04:40:00Z",
      "resources": [
        {
          "id": "math-probability-b/试卷/2026秋-模拟题/01.pdf",
          "title": "01",
          "kind": "paper",
          "type": "pdf",
          "path": "公共基础/概率论与数理统计B/试卷/2026秋-模拟题/01.pdf",
          "size": 239008,
          "sha256": "...",
          "term": "2026秋",
          "group": "2026秋-模拟题",
          "tags": ["模拟"],
          "origin": "community_archive",
          "license": "all-rights-reserved-by-author",
          "updatedAt": "2026-12-28T04:40:00Z"
        }
      ]
    }
  ]
}
```

### 字段约定
- **目录与 `kind` 映射**：`试卷/` → `paper`、`课件/` → `slides`、`资料/` → `material`。
- **学期继承与套系分组（`term` / `group`）**：
  - 课程目录本身**不带年份学期**，年份学期下沉到文件名（如 `2024秋-期末-回忆版.pdf`）或下级子目录（如 `课件/2024秋-张老师/01-极限.pdf`）。
  - 构建脚本会自动识别 `2024秋`、`2024-秋`、`2024-2025-1` 等写法并归一化；当文件位于 `试卷/`、`课件/`、`资料/` 下的子目录时，会自动输出 `group`（如 `"2024秋-张老师"`）并从子目录名继承 `term` 与标签。
  - 同一课程内的 `resources` 按「`paper` → `slides` → `material`」以及「最新学期优先」自动排序。
- **下载地址拼接**：
  - 仓内资源含相对字段 `path`，客户端按 `repo.fileBaseUrls` 顺序做 URL 编码拼接并自动故障回退。
  - 外部/Release 资源直接含完整 HTTPS `url`。
- **权利标识 `origin`**：
  - `original`：社区原创（默认 `CC-BY-NC-SA-4.0`）
  - `community_archive`：历届流传/第三方资料（默认 `all-rights-reserved-by-author`）
  - `external`：外部合规链接
