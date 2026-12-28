# 投稿与维护指南（CONTRIBUTING）

感谢你为上海理工大学的学弟学妹分享复习资料！

## 1. 两种投稿方式

### 方式 A：通过 Pull Request 投稿（推荐）
1. Fork 本仓库并克隆到本地。
2. 在 `courses/公共基础/` 或 `courses/<开课学院>/` 下找到对应课程目录（若不存在则按规范新建）。
3. 将文件放入课程目录下的对应子目录：
   - `试卷/`：往年真题、回忆版试卷、期中/期末样卷
   - `课件/`：课程 PPT / 复习讲义
   - `资料/`：考前速查表、公式表、笔记、参考答案与题解
4. 本地校验（可选，PR 也会由 GitHub Actions 自动校验）：
   ```bash
   python scripts/build_index.py --check
   ```
5. 提交 PR，并勾选 PR 模板中的权利与隐私自检项。

### 方式 B：通过 Issue 表单投稿（无需会 Git）
直接在 GitHub 打开 [**投稿复习资料表单**](https://github.com/extrisha/OpenXam-USST/issues/new?template=submit_material.yml)，按提示填写课程名、资料类型与附件/网盘链接即可。

---

## 2. 目录与文件命名规范

- **顶层分类**：
  - 全校公共必修课（高数、线代、概率论、大物、大英、思政、公共计算机等）放 `courses/公共基础/`。
  - 学院专业课放 `courses/<开课学院>/`，学院名需与 `repo.json` 中的 `colleges` 列表一致。
- **单文件体积限制**：
  - 直接提交到 Git 仓库的单个文件不得超过 **15 MB**（CI 会拦截超大文件）。
  - 超过 15 MB 的资料或大型合集，由维护者上传至本仓库的 **GitHub Releases**（如 `assets-v1`），再登记到课程的 `course.json` → `externalResources` 中。
- **推荐文件命名**：
  - `学年学期-阶段-说明.后缀`，例如：
    - `2024秋-期末-回忆版.pdf`
    - `2023春-期中-含答案.pdf`
    - `期末公式速查.md`
  - 构建脚本会自动从文件名提取 `term`（如 `2024秋`）与标签（如 `期中`、`期末`、`回忆版`、`含答案`），无需每个文件都手写 JSON。
- **禁止上传的文件类型**：
  - `.exe`、`.msi`、`.bat`、`.cmd`、`.ps1`、`.sh`、`.apk`、`.dmg`、`.dll` 等可执行文件或安装包。

---

## 3. `course.json` 最小模板

新建课程目录时，在课程目录下创建 `course.json`（完整字段定义见 [docs/schema.md](docs/schema.md)）：

```json
{
  "id": "math-calculus-a1",
  "name": "高等数学A(1)",
  "aliases": ["高数上", "高等数学上", "高等数学A1"],
  "courseCodes": ["08001010"],
  "college": "理学院",
  "tags": ["大一必修", "公共数学"],
  "examFormat": "闭卷"
}
```

- `id`：全局唯一的英文小写 slug（`[a-z0-9-]`），后续哪怕移动目录也不会破坏插件收藏记录。
- `courseCodes`：教务系统中的课程代码（可填多个），用于与「理堂」课表自动精确匹配。
- `aliases`：常见简称/别称，用于搜索和模糊匹配。

---

## 4. 维护者操作：版权撤稿与清理 Git 历史

当收到合法的版权或隐私撤稿请求时：

1. 若该文件托管在 **GitHub Releases**，先删除对应的 Release 资产并从 `course.json` 的 `externalResources` 中移除该条目。
2. 若该文件曾直接提交进 **Git 历史**，普通 `git rm` 不会清除历史记录，请使用 `scripts/purge_file.ps1` 生成并核对 `git filter-repo` 清理步骤，确认无误后再执行清理与强推，并触发一次重新部署刷新 Cloudflare Pages 缓存。
