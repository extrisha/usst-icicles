# usst-icicles 数据协议规范（Schema v1）

本文档定义 `usst-icicles` 的 `course.json` 输入规范、仓库硬性命名规则与 CI 输出的 `index.json` 协议，供 `web/` 静态浏览页与「理堂」扩展模块对接。

---

## 1. `course.json`（极简规范）

路径：`courses/<课程名>/course.json`

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `name` | `string` | 是 | 课程名称（唯一必填字段） |
| `aliases` | `string[]` | 否 | 常见简称/别名（如 `["概率B", "概率统计B"]`），用于搜索及与理堂课表归一化匹配 |
| `id` | `string` | 否 | 可选自定义稳定 ID；省略时默认直接使用课程目录名 |
| `fileMeta` | `object` | 否 | 按课程内相对路径覆盖元数据，**支持目录前缀级配置与单文件级覆盖**（如 `"试卷/2026秋-期末-模拟": { "contributor": "@handle" }` 自动作用于该目录下全部文件） |
| `externalResources` | `array` | 否 | 登记超大文件（>15 MB 的 GitHub Releases 资产）或合规外部链接 |

最小合法示例：
```json
{
  "name": "概率论与数理统计B"
}
```

---

## 2. 仓库目录与命名硬性规则（写死于 `repo.json`）

每门课程目录固定包含 `course.json`、`README.md`（默认仅 `# <课程名>`，正文自由编写）、`试卷/`、`课件/`、`资料/`：

- **`试卷/`（`kind: "paper"`）**：一级合集子目录名或直接放在 `试卷/` 下的单文件名（去后缀），须匹配：
  ```regex
  ^((?:20\d{2}(?:春(?:-短)?|秋(?:-短)?|未知)|未知))-(期中|期末|通用)-(真题|回忆版|模拟)(?:-([^/]+))?$
  ```
- **`课件/`（`kind: "slides"`）**：一级合集子目录名或直接放在 `课件/` 下的单文件名（去后缀），须匹配：
  ```regex
  ^((?:20\d{2}(?:春(?:-短)?|秋(?:-短)?|未知)|未知))(?:-([^/]+))?$
  ```
- **`资料/`（`kind: "material"`）**：自由命名（`[任意]`）；若路径或文件名中包含学期（如 `2026秋`），构建脚本仍会自动提取 `term`。

---

## 3. `index.json`（客户端消费的静态索引）

构建脚本 `scripts/build_index.py` 将仓库编译为 `dist/index.json`：

```json
{
  "schemaVersion": 1,
  "generatedAt": "2026-12-28T05:15:00Z",
  "repo": {
    "id": "usst-icicles",
    "name": "usst-icicles 上理课程资料库",
    "indexMirrors": [
      "https://icicles.sawayaka516.top/index.json",
      "https://raw.githubusercontent.com/extrisha/usst-icicles/index/index.json",
      "https://gh-proxy.com/https://raw.githubusercontent.com/extrisha/usst-icicles/index/index.json"
    ],
    "fileBaseUrls": [
      "https://icicles.sawayaka516.top/files/",
      "https://raw.githubusercontent.com/extrisha/usst-icicles/main/courses/",
      "https://gh-proxy.com/https://raw.githubusercontent.com/extrisha/usst-icicles/main/courses/"
    ]
  },
  "stats": {
    "courseCount": 18,
    "resourceCount": 10
  },
  "contributors": ["@example"],
  "courses": [
    {
      "id": "概率论与数理统计B",
      "name": "概率论与数理统计B",
      "dirPath": "概率论与数理统计B",
      "aliases": ["概率统计B", "概率B", "概率论B", "概率论与数理统计"],
      "contributors": ["@example"],
      "readmePath": "概率论与数理统计B/README.md",
      "resourceCount": 10,
      "updatedAt": "2026-12-28T04:42:00Z",
      "resources": [
        {
          "id": "概率论与数理统计B/试卷/2026秋-期末-模拟/01.pdf",
          "title": "01",
          "kind": "paper",
          "type": "pdf",
          "path": "概率论与数理统计B/试卷/2026秋-期末-模拟/01.pdf",
          "size": 239008,
          "sha256": "...",
          "term": "2026秋",
          "group": "2026秋-期末-模拟",
          "stage": "期末",
          "paperType": "模拟",
          "tags": ["期末", "模拟"],
          "origin": "community_archive",
          "license": "all-rights-reserved-by-author",
          "updatedAt": "2026-12-28T04:42:00Z"
        }
      ]
    }
  ]
}
```

### 字段约定
- **排序**：课程列表按「资料数降序 → 课程名」排列；单门课内资源按「`paper` → `slides` → `material`」与「最新学期优先（`未知` 与无学期排在后面）」排列。
- **下载地址拼接**：仓内资源含相对字段 `path`，客户端按 `repo.fileBaseUrls` 顺序做 URL 编码拼接并自动故障回退；外部/Release 资源直接含完整 HTTPS `url`。
- **权利标识 `origin`**：
  - `original`：社区原创（默认 `CC-BY-NC-SA-4.0`）
  - `community_archive`：历届流传/第三方资料（默认 `all-rights-reserved-by-author`）
  - `external`：外部合规链接
