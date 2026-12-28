# OpenXam-USST

> 上海理工大学（USST）开源课程复习资料与真题仓库，同时作为「理堂」扩展模块的默认开放资料源。

- **在线索引入口**：`https://openxam.sawayaka516.top/index.json`（Cloudflare Pages 优先，支持 GitHub Raw 与 `gh-proxy` 镜像回退）
- **定位**：围绕上海理工大学各科目**试卷、课件、复习资料与课程攻略**建立结构化、可检索、可自动匹配课表的社区资料库。
- **非官方声明**：本项目由学生社区自发维护，完全免费、非营利，与上海理工大学官方无隶属关系。

---

## 目录与命名规范（CI 强校验）

采用扁平单层结构 `courses/<课程名>/`，每门课程固定包含 `course.json`、`README.md`、`试卷/`、`课件/`、`资料/`：

```text
courses/
└─ <课程名>/
   ├─ course.json                                      # 极简元数据（仅 name 必填）
   ├─ README.md                                        # 课程说明与攻略（自由编写，默认 `# <课程名>`）
   ├─ 试卷/
   │  └─ {YYYY}{学期}-{阶段}-{类型}[-说明]              # 单文件或合集子目录，如 2026秋-期末-模拟/01.pdf
   ├─ 课件/
   │  └─ {YYYY}{学期}[-教师][-说明]                     # 单文件或合集子目录，如 2026秋-张老师/
   └─ 资料/
      └─ [任意]                                        # 跨学期通用速查、公式表、笔记、题解等
```

- **`{学期}`**：`春` | `春-短` | `秋` | `秋-短`（年份未知可用 `2023未知` 或 `未知` 兜底）
- **`{阶段}`**：`期中` | `期末` | `通用`
- **`{类型}`**：`真题` | `回忆版` | `模拟`（答案随对应试卷同放）

---

## 已收录课程索引

<!-- COURSE_INDEX:START -->
| 课程名 | 资料数 | 入口 |
| :--- | :---: | :--- |
| 概率论与数理统计B | 10 | [查看目录](courses/%E6%A6%82%E7%8E%87%E8%AE%BA%E4%B8%8E%E6%95%B0%E7%90%86%E7%BB%9F%E8%AE%A1B) |
| 人体生理学 | 0 | [查看目录](courses/%E4%BA%BA%E4%BD%93%E7%94%9F%E7%90%86%E5%AD%A6) |
| 人体解剖学 | 0 | [查看目录](courses/%E4%BA%BA%E4%BD%93%E8%A7%A3%E5%89%96%E5%AD%A6) |
| 大学物理A(1) | 0 | [查看目录](courses/%E5%A4%A7%E5%AD%A6%E7%89%A9%E7%90%86A%281%29) |
| 大学物理A(2) | 0 | [查看目录](courses/%E5%A4%A7%E5%AD%A6%E7%89%A9%E7%90%86A%282%29) |
| 工程制图(1) | 0 | [查看目录](courses/%E5%B7%A5%E7%A8%8B%E5%88%B6%E5%9B%BE%281%29) |
| 工程制图(2) | 0 | [查看目录](courses/%E5%B7%A5%E7%A8%8B%E5%88%B6%E5%9B%BE%282%29) |
| 工程力学C | 0 | [查看目录](courses/%E5%B7%A5%E7%A8%8B%E5%8A%9B%E5%AD%A6C) |
| 工程学导论(1组) | 0 | [查看目录](courses/%E5%B7%A5%E7%A8%8B%E5%AD%A6%E5%AF%BC%E8%AE%BA%281%E7%BB%84%29) |
| 数字电子技术 | 0 | [查看目录](courses/%E6%95%B0%E5%AD%97%E7%94%B5%E5%AD%90%E6%8A%80%E6%9C%AF) |
| 普通化学B | 0 | [查看目录](courses/%E6%99%AE%E9%80%9A%E5%8C%96%E5%AD%A6B) |
| 普通化学实验 | 0 | [查看目录](courses/%E6%99%AE%E9%80%9A%E5%8C%96%E5%AD%A6%E5%AE%9E%E9%AA%8C) |
| 模拟电子技术 | 0 | [查看目录](courses/%E6%A8%A1%E6%8B%9F%E7%94%B5%E5%AD%90%E6%8A%80%E6%9C%AF) |
| 电工与电子学 | 0 | [查看目录](courses/%E7%94%B5%E5%B7%A5%E4%B8%8E%E7%94%B5%E5%AD%90%E5%AD%A6) |
| 电路原理 | 0 | [查看目录](courses/%E7%94%B5%E8%B7%AF%E5%8E%9F%E7%90%86) |
| 线性代数B | 0 | [查看目录](courses/%E7%BA%BF%E6%80%A7%E4%BB%A3%E6%95%B0B) |
| 高等数学A(1) | 0 | [查看目录](courses/%E9%AB%98%E7%AD%89%E6%95%B0%E5%AD%A6A%281%29) |
| 高等数学A(2) | 0 | [查看目录](courses/%E9%AB%98%E7%AD%89%E6%95%B0%E5%AD%A6A%282%29) |
<!-- COURSE_INDEX:END -->

---

## 收录红线（投稿前必读）

为保护仓库与所有贡献者，以下内容**一律不收录**：

- ❌ 出版社正式出版的整本教材 / 教辅完整扫描 PDF
- ❌ 带有保密要求、尚未考完或教师明确声明禁止传播的试卷与内部课件
- ❌ 含未打码个人隐私（学号、姓名、作业批改记录、教师私人联系方式等）的文件
- ❌ 与课程复习无关的广告、引流或可疑可执行文件（`.exe` / `.bat` / `.apk` 等）

我们欢迎：
- ✅ 自制考前速查表、公式汇总、知识框架、Markdown 笔记与错题解析
- ✅ 公开往年真题 / 回忆版试卷 / 模拟卷与参考答案
- ✅ 课程重点课件与考试避坑指南（写在课程 `README.md`）

---

## 如何投稿

我们提供纯 GitHub 双轨投稿，并在 [CONTRIBUTING.md](CONTRIBUTING.md) 中准备了**两段可直接复制的 AI 辅助投稿提示词**（支持 Cursor / Claude Code / Codex / Antigravity 与 DeepSeek / 豆包 / ChatGPT）：

1. **Pull Request 投稿**（推荐，可用 AI 一键整理、命名、留名并校验）：详见 [AI 提示词与 PR 指南](CONTRIBUTING.md#2-一键复制ai-辅助投稿提示词)。
2. **Issue 表单投稿**（不会 Git 也能 1 分钟投稿）：点击 [**New Issue → 投稿复习资料**](https://github.com/extrisha/OpenXam-USST/issues/new?template=submit_material.yml) 上传附件或链接，由维护者审核入库。

---

## 致谢与贡献者

<!-- CONTRIBUTORS:START -->
感谢每一位分享试卷、课件与笔记的同学！欢迎通过 PR 或 Issue 投稿，并在 `course.json` 或表单中留下你的昵称 / `@GitHubID`。
<!-- CONTRIBUTORS:END -->

---

## 许可协议与版权撤稿

本仓库采用**分层许可声明**（详见 [LICENSE](LICENSE)）：
- **工程代码与脚本**（`scripts/`、`docs/`、`.github/` 等）：采用 [MIT License](LICENSE-CODE)。
- **社区原创笔记与攻略**：默认采用 [CC BY-NC-SA 4.0](LICENSE-CONTENT)（署名-非商业-相同方式共享），**严禁商用与打包倒卖**。
- **历届流传 / 第三方资料**：著作权归原作者所有，本仓库仅作非营利学习交流索引存档，不主张版权亦不再授权。

> **版权与隐私撤稿通道（Notice & Takedown）**
> 若您发现任何文件侵犯了您的著作权或包含个人隐私信息，请通过 [**版权与隐私撤稿表单**](https://github.com/extrisha/OpenXam-USST/issues/new?template=copyright_takedown.yml) 提交说明，我们承诺核实后 **24~48 小时内无条件移除并清理记录**。
