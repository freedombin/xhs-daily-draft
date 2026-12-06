# xhs-daily-draft

小红书「每天一篇，自动存草稿箱」的 skill 包。

**只存草稿，不发布。** 脚本把写好的长文推进小红书创作页、点「暂存离开」，存在草稿箱里；最后那一下「发布」永远由你自己在 App 里点。

## 仓库里有什么

```
xhs-daily-draft/
├── dsh/SKILL.md                  DeepSeek Harness 版：本机生成 + 调脚本存草稿
├── hermes/SKILL.md               Hermes 版：云端只生成与校验，落盘待接力
├── scripts/validate_draft.py     meta.json 硬校验（纯标准库，Windows / Linux 都能跑）
├── references/compliance.md       合规依据（平台规则 + AI 生成内容标识办法）
└── seed/content/
    ├── style.md                  文案风格模板（账号人设、硬性格式、结构模板）
    └── topics.md                 选题库模板（四态标记，换成你自己的选题）
```

## 两个版本的区别

| | DSH 版（`dsh/`） | Hermes 版（`hermes/`） |
|---|---|---|
| 跑在哪 | 本机 Windows | 云端 Linux（Hermes agent） |
| 做什么 | 选题 → 写稿 → 生成 `meta.json` → 调 `save_draft.ps1` 推进创作页「暂存离开」 | 选题 → 写稿 → `validate_draft.py` 校验 → 写入 `pending/<日期>/` |
| 浏览器 | 本机专用 Edge（独立 profile + CDP 桥） | 不碰浏览器 |
| 发布 | 用户在 App 里点 | 用户在 App 里点 |

两版的选题库用同一套四态行首标记串起来：

| 标记 | 含义 |
|---|---|
| `- [ ]` | 可用选题 |
| `- [~]` | 已生成，待存草稿 |
| `- [x]` | 已存进草稿箱 |
| `- [!]` | 失败，需人工处理 |

## 安装

### DeepSeek Harness

DSH 的 skill 是一级目录包：`<skill 根>/<名字>/SKILL.md`，frontmatter 必填 `name`（kebab-case）与 `description`。

| 位置 | 可见范围 |
|---|---|
| `%USERPROFILE%\.dsh\skills\xhs-daily-draft\SKILL.md` | 用户级，所有工作区的 agent 都可见 |
| `<项目根>\.dsh\skills\xhs-daily-draft\SKILL.md` | 项目级，只对该项目可见；与用户级同名时项目级优先 |

把 `dsh/SKILL.md` 拷到对应位置即可。目录会被监视，改完自动热重载，不用重启。

> DSH 版 skill 依赖一个配套的本地项目目录（选题库、风格文件、PowerShell / Node 脚本）。本仓库只收录 skill 定义本身，脚本部分见文末「与 hermes-xhs-ops 的关系」。

### Hermes

Hermes 的 skill 放在 `~/.hermes/skills/<分类>/<名字>/SKILL.md`，同样要求 frontmatter 有 `name` 与 `description`。

把 `hermes/SKILL.md` 拷到 `~/.hermes/skills/content-creation/xhs-daily-draft/SKILL.md`，并把 `scripts/`、`references/`、`seed/content/` 一并放到该 skill 目录下。数据目录与 skill 目录分离（例如 `~/xhs-daily-draft/`），重新部署 skill 不会覆盖已有数据。

## 写稿的硬性格式

| 字段 | 限制 |
|---|---|
| `title` | ≤ 20 字 |
| `body` | ≤ 1000 字，纯文本，不用 Markdown（小红书不渲染） |
| `description` | ≤ 100 字，3~5 个 `#话题` |

`meta.json` 的结构：

```json
{
  "date": "<today>",
  "title": "标题（≤20字）",
  "body": "正文（≤1000字，换行用 \\n）",
  "description": "一句总结 + #话题1 #话题2 #话题3",
  "images": [],
  "saveDraft": true,
  "visibility": "private",
  "contentType": "笔记含AI合成内容",
  "sourceType": "",
  "original": "true",
  "session": "xhs-draft"
}
```

- `contentType` 固定 `笔记含AI合成内容`（创作页「内容类型声明」下拉里的选项原文，已实测确认）。
- `saveDraft` 固定 `true`；`images` 在纯生成侧固定 `[]`。
- `original` 填 `"true"` 打开「原创声明」开关。

## 校验门

```bash
python3 scripts/validate_draft.py <meta.json>
```

- exit 0 → 通过；warnings（标题党、敏感领域词）建议顺手消掉。
- exit 1 → 按 `errors` 逐条改正后重写文件再跑一次。
- exit 2 → 文件不是合法 JSON 或用法错误。

被拦的内容：外链 / 域名 / 微信号 / QQ / 手机号 / 其它平台账号 / 引流话术 / 正文行首的 Markdown 符号 / `**` 与三反引号 / 超长字段 / 缺少或错误的话题数 / `contentType` 不对 / `saveDraft` 非 true / `images` 非空 / 文件带 UTF-8 BOM。

也可以用内置样例自检：

```bash
python3 scripts/validate_draft.py --selftest
```

## 合规边界

- **只存草稿，不发布**：不点「发布」，不代发，不做点赞评论，不做批量与矩阵号。
- **AI 生成内容必须主动声明**：《人工智能生成合成内容标识办法》（2025-09-01 施行）第十条要求发布生成合成内容时主动声明并使用平台标识功能，配套 GB 45438-2025。
- 用户协议 4.1 禁止未经授权的第三方软件登录；品牌号规范 04.e 禁止用软件操控小红书 APP 发笔记 / 点赞 / 评论。本项目只在创作服务平台**网页端**操作你自己的账号。
- 社区规范 4.4.3：批量 / 高频 / 机器发布是明确禁止项 —— 每天一篇，发布由人完成。
- 草稿存在**浏览器本地**，清除浏览器数据会被删除；长文笔记最多保存 100 篇草稿，存完顺手清理旧的。

完整依据见 [`references/compliance.md`](references/compliance.md)。

## 与 hermes-xhs-ops 的关系

浏览器侧的 `publish_auto.py` 来自 [zhaotui/hermes-xhs-ops](https://github.com/zhaotui/hermes-xhs-ops)（MIT），原本是给 Hermes Agent 写的插件。本项目把它的 Kimi WebBridge 换成了自建的零依赖 Node CDP 桥，修掉了 Windows 下的三处坑（图片路径按 Windows 原样处理、curl 默认编码、按「点暂存就算成功」误报成功），因此不依赖 Hermes，可以在任意本地 agent 环境里用。

那部分脚本（`bridge.js` / `publish_auto.py` / `save_draft.ps1` / `start_browser.ps1` 等）**不在本仓库**，本仓库只收录 skill 定义、校验脚本、合规参考与内容模板。

## 脱敏说明

本仓库是脱敏后的公开版本：

- 不含任何账号凭据、cookie、token、真实账号昵称；
- 不含真实选题与真实成稿（`seed/content/topics.md` 是空模板）；
- 不含运行日志；
- 不含任何机器的绝对路径或服务器地址 —— SKILL.md 里的路径用 `%USERPROFILE%`（Windows）与 `~`（Linux）表示，需要按自己的环境展开。