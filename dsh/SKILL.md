---
name: xhs-daily-draft
description: 生成一篇小红书长文并自动存进小红书草稿箱（不发布）。当用户要求"写今天的笔记""存草稿""发小红书草稿""每天定时存一篇"时使用。流程=读选题库与风格要求→写标题/正文/描述→生成 meta.json→调 save_draft.ps1 推送到创作页并点"暂存离开"→回报结果。
whenToUse: 用户提到小红书、xhs、笔记、存草稿、每日一篇、daily draft 时使用。
---

# 小红书每日草稿（xhs-daily-draft）

把一篇写好的长文**推进小红书创作页并存进草稿箱**，最终发布由用户自己点。
**绝对不要点「发布」**，脚本只点「暂存离开」。

## 项目位置

```
%USERPROFILE%\Documents\deepseek-harness\default-workspace\xhs-daily-draft\
├── config.json          # 端口 / 声明选项 / 限制值
├── content\topics.md    # 选题库
├── content\style.md     # 文案风格与硬性格式约束
├── assets\              # 配图（jpg/png/webp，单张 ≤32MB）
├── drafts\<日期>\       # 每次生成的 meta.json + note.md
├── logs\                # 运行日志
└── scripts\             # bridge.js / publish_auto.py / save_draft.ps1 / verify_draft.py / delete_draft.py
```

> `%USERPROFILE%` = `C:\Users\<你的用户名>`；目录名固定为 `xhs-daily-draft`。

> 路径里的 `%USERPROFILE%` 是环境变量：terminal 里用 `echo %USERPROFILE%` 即可展开成 `C:\Users\<你的用户名>`；用文件工具前先展开成绝对路径。

## 执行步骤

### 1. 选题
读 `content\topics.md`，取**第一个没有打勾**的选题（`- [ ]`）。
如果全部用完，在文件末尾「新增选题」区追加新选题后再用。

### 2. 写内容
读 `content\style.md`，按它的结构/语气/禁忌写。

硬性格式（超了必须重写）：

| 字段 | 限制 |
|---|---|
| 标题 title | ≤ 20 字符 |
| 正文 body | ≤ 1000 字符 |
| 描述 description | ≤ 100 字符，含 3~5 个 #话题 |

注意：不要用 Markdown 语法（`#`、`**`、`-`），小红书不渲染，会显示成原样字符。

### 3. 写 meta.json
在 `drafts\<YYYY-MM-DD>\` 下写 `meta.json`（UTF-8）：

```json
{
  "date": "<今天 YYYY-MM-DD>",
  "title": "标题（≤20字）",
  "body": "正文（≤1000字）",
  "description": "结尾总结 + #话题1 #话题2 #话题3",
  "images": [],
  "saveDraft": true,
  "visibility": "private",
  "contentType": "笔记含AI合成内容",
  "sourceType": "",
  "original": "true",
  "session": "xhs-draft"
}
```

- `images`：有配图就填**原生 Windows 绝对路径**（如 `C:\\Users\\...\\assets\\a.jpg`），
  路径**不能含中文**，否则上传会失败；没有配图就填 `[]`（走纯文字长文）。
- `contentType`：**固定填 `笔记含AI合成内容`**（创作页"内容类型声明"下拉里的原文，
  2026-12-06 实测确认；另一个选项是"内容包含营销广告"）。这是《AI生成合成内容标识办法》
  要求的 AI 标识，不要留空。
- `original`：填 `"true"` 打开"原创声明"开关。
- `sourceType`："内容来源声明"没探到可靠选项，留空即跳过该步。
- `visibility`：草稿模式下**不生效**（脚本在"设置可见范围"之前就已退出），仅作字段占位，草稿可见性为平台默认。
- 生成前先读 `config.json`：`contentType` / `original` / 字数上限以它的 `publish` 与 `limits` 为准；
  `limits` 脚本侧会强制校验，超长直接 exit 2，不会推送浏览器。

同时写一份人看的 `note.md`（同样的内容，方便用户核对/改）。

### 4. 存草稿

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\save_draft.ps1 -Meta drafts\<YYYY-MM-DD>\meta.json
```

（在 `xhs-daily-draft` 目录下执行；脚本会自动起 CDP 桥和专用 Edge，存完还会顺手清理旧草稿，
默认只留最新 3 篇 —— 长文草稿上限 100 篇，别让它堆着。）

### 5. 回报
- exit 0 → "已存进草稿箱"，并把标题/话题/配图数告诉用户，提醒去 App 草稿箱发布。
  **然后立刻回写 `content\topics.md`**：把刚用的那行改成 `- [x] N. 选题（YYYY-MM-DD 已存草稿）`。
  这是防止明天重复选同一条的唯一手段；exit 3 / 失败时**不要**打勾，让明天能重选。
- exit 3 → "已点击暂存但结果未知"，让用户去草稿箱确认一次。
- 其它非 0 → 失败，把脚本日志里的失败步骤和原因原样转述，并给出建议
  （常见：未登录 → 让用户在弹出的 Edge 窗口扫码登录；页面结构变了 → 看 logs/ 里最新的日志）。

可选核对：
```powershell
python scripts\verify_draft.py --title "标题"
```

## 硬性规则

1. **只存草稿，不发布**：不要改脚本去点「发布」，也不要绕过 `save_draft.ps1` 直接调 `publish_auto.py --auto-publish`。
2. **每天一篇**：不做批量、不做矩阵号、不加评论/点赞自动化。
3. **AI 声明**：内容是 AI 生成的，`contentType` 必须填 `笔记含AI合成内容`（依据《AI生成合成内容标识办法》
   2025-09-01 施行、GB 45438-2025），并提醒用户发布前在 App 里确认这个标识仍然勾着。
4. **不写引流内容**：不放外链、联系方式、二维码，不搬运他人原文。
5. 失败就如实说失败，不要重试超过 2 次（避免触发平台风控）。

## 环境注意（本机实测）

- 只有 **Windows PowerShell 5.1**（无 pwsh）；执行策略禁止直接跑 .ps1 → 必须
  `powershell -NoProfile -ExecutionPolicy Bypass -File`。
- 含中文的 .ps1 必须是 **UTF-8 带 BOM**，否则 PS 5.1 解析报错。
- 草稿存在**专用 Edge profile 的本地**（`%LOCALAPPDATA%\xhs-draft-browser\profile`），
  清这个 profile 的浏览器数据会连草稿一起没。
- 别关掉 Edge 的**最后一个**标签页，那等于退出浏览器，CDP 端点随即失效。
