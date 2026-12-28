# usst-icicles

```text
这个项目本是和朋友们闲聊时的临时起意。
感谢 QSCTech/zju-icicles 提供的仓库构建思路！为他们点个星吧！
```

> 上海理工大学（USST）开源课程复习资料与真题仓库，同时作为「理堂」扩展模块的默认资料源。  
> 在线索引：`https://icicles.sawayaka516.top/index.json`

## 警告

> 引用自 [QSCTech/zju-icicles](https://github.com/QSCTech/zju-icicles)

下列内容为不适合上传的内容。如果你认为缺少这些资料将会影响资源的完整性，请优先考虑放在校内资源平台，或联系你的教师并由教师发布。建议你撰写一个 README 文档并放置一些链接或指引文字来帮助找到这些资源：

- ❗ 盗版电子书 / 付费电子书
- ❗ 盗版 / 破解版 / 绿色版付费软件及其安装包
- ❗ 课程 / 教师主页上列出的内容（请在获得教师许可后上传）
- ❗ 含未打码个人隐私（学号、姓名、批改记录、教师私人联系方式等）的文件
- ✖️ 不要投稿你自己都不知道是什么玩意的 AI 生成内容，请合理使用 AI 辅助，我们欢迎真正有助于复习备考的优质材料
- ❓ 如果你认为本仓库的一些文件侵犯了您的权益，请点击 [**提交版权或隐私撤稿申请**](https://github.com/extrisha/usst-icicles/issues/new?template=copyright_takedown.yml)，我们将在核实后 **24~48 小时内** 从仓库中彻底清除

## 如何投稿

选一种顺手的方式即可，**单文件上限 15 MB**（更大的合集请在表单里直接贴链接）：

1. **不会 Git（30 秒搞定，最推荐）** 👉 [**点此填写投稿表单**](https://github.com/extrisha/usst-icicles/issues/new?template=submit_material.yml)  
   填一下课程名、把文件拖进文本框（或贴网盘链接）、写上你想留的昵称或 `@GitHubID`，点提交就行，其余交给我们整理。
2. **会用 Git / AI 编程工具（直接提 PR）** 👉 展开下方折叠栏，30 秒看清规则或直接复制提示词让 AI 帮你干完。

<details>
<summary><b>展开：PR 目录规范、留名方式与一键 AI 提示词</b></summary>

### 目录与命名规则（CI 强校验）

```text
courses/
└─ <课程名>/
   ├─ course.json                            # 仅 name 必填（可运行 python scripts/new_course.py "<课程名>" 一键生成）
   ├─ README.md                              # 课程说明与攻略（默认仅 `# <课程名>`，自由编写）
   ├─ 试卷/{时间}-{阶段}-{类型}[-说明]        # 单文件或合集子目录，如 2026秋-期末-模拟/01.pdf
   ├─ 课件/{时间}[-教师][-说明]               # 单文件或合集子目录，如 2026秋-张老师/（建议写「某老师/课程组」）
   └─ 资料/[任意]                             # 跨学期通用笔记、公式表、速查、题解等
```

- **`{时间}`**：`20xx春` | `20xx春-短` | `20xx秋` | `20xx秋-短` | `20xx未知` | `未知`
- **`{阶段}`**：`期中` | `期末` | `通用`
- **`{类型}`**：`真题` | `回忆版` | `模拟`（参考答案直接放在对应试卷目录里）
- **自愿留名**：在对应课程 `course.json` 里按目录路径写一行 `fileMeta` 即可自动署名（同时汇总到下方致谢名单与理堂插件）：
  ```json
  {
    "name": "概率论与数理统计B",
    "fileMeta": {
      "试卷/2026秋-期末-模拟": { "contributor": "@你的GitHubID 或昵称" }
    }
  }
  ```
- **提交前校验**：`python scripts/build_index.py --check`

### 一键复制给 AI 的投稿提示词（Cursor / Antigravity / Claude Code / Codex）

```text
请帮我把本地目录 <这里填待投稿文件夹路径> 里的复习资料整理到当前 usst-icicles 仓库：
1. 读取 repo.json 遵守全部目录与命名规范（单文件 ≤15 MB，跳过可执行文件与含个人隐私的文件）。
2. 目标课程 courses/<课程名>/ 不存在时，用 `python scripts/new_course.py "<课程名>"` 创建骨架。
3. 按规则归入 试卷/{时间}-{阶段}-{类型}[-说明]、课件/{时间}[-教师][-说明] 或 资料/（答案放对应试卷目录）。
4. 我的署名是 <填昵称 / @GitHubID / 匿名>；若非匿名，在对应 course.json 的 fileMeta 按合集目录写一行 contributor。
5. 运行 `python scripts/build_index.py --check` 和 `python scripts/build_index.py --update-readme` 确保 0 报错，输出变更摘要供我核对（不要自动 git push）。
```

</details>

## 致谢与贡献者

<!-- CONTRIBUTORS:START -->
感谢每一位分享试卷、课件与笔记的同学！欢迎通过 PR 或 Issue 投稿，并在 `course.json` 或表单中留下你的昵称 / `@GitHubID`。
<!-- CONTRIBUTORS:END -->

## 许可协议

本项目由学生社区自发维护，完全免费、非营利，与上海理工大学官方无隶属关系。采用分层许可（详见 [LICENSE](LICENSE)）：

- **工程代码与脚本**：[MIT License](LICENSE-CODE)
- **社区原创笔记与攻略**：[CC BY-NC-SA 4.0](LICENSE-CONTENT)（严禁商用与打包倒卖）
- **历届流传 / 第三方资料**：著作权归原作者所有，本仓仅作非营利学习交流索引存档，不主张版权亦不再授权
