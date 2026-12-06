---
name: xhs-daily-draft
description: 生成一篇小红书长文草稿并落盘待存（只生成与校验，不碰浏览器、不发布）。当用户提到小红书、xhs、笔记、存草稿、每日一篇、daily draft，或要求"写今天的草稿"时使用。流程=对账 results→预检同日幂等→从 topics.md 选题→按 style.md 写稿→validate_draft.py 硬校验→写入 pending/<日期>/，由 Windows 侧每天 09:00 接力推进创作页「暂存离开」。
version: 1.0.0
license: UNLICENSED
platforms: [linux]
metadata:
  hermes:
    tags: [xiaohongshu, xhs, draft, content-creation, daily]
    related_skills: []
---

# 小红书每日草稿（xhs-daily-draft）

## Overview

Hermes 只负责「选题 → 写稿 → 校验 → 落盘到 `pending/`」。把内容推进小红书创作页并点「暂存离开」由 Windows 侧任务计划每天 09:00 通过 ssh/scp 拉取 `pending/` 完成；Hermes 不调用 PowerShell/CDP，不发布，发布永远由用户在 App 里自己点。

半自动接力靠 `content/topics.md` 的行首标记串起来：

| 标记 | 含义 | 谁改 |
|---|---|---|
| `- [ ]` | 可用选题 | — |
| `- [~]` | 已生成，待 Windows 存草稿 | Hermes（选中即改） |
| `- [x]` | 已存进草稿箱 | Hermes（对账时改） |
| `- [!]` | 失败，需人工处理 | Hermes（对账时改） |

## When to Use

- 用户要求"写今天的草稿""今日小红书""每日一篇""存草稿""用 xhs-daily-draft 跑一下"。
- 用户问"昨天那篇存上了吗"：先走 Workflow 第 1 步对账，再回答。
- 定时任务每天 08:30 触发本 Skill。

不要用于：发布、点赞、评论、配图上传、批量多账号，或任何要求绕过校验门的请求；这些直接说明边界。

## Environment

路径里的 `~` 是 Hermes 运行用户的家目录（shell 里自动展开），直接用：

> 提示：`~` 与 `$HOME` 只有 shell（terminal）命令会自动展开。用 read_file / write_file 这类文件工具时，先在 terminal 跑一次 `echo $HOME` 拿到家目录的绝对路径，再拼成绝对路径传进去。

```text
SKILL_DIR=~/.hermes/skills/content-creation/xhs-daily-draft
DATA=~/xhs-daily-draft
DATA/content/topics.md      选题库（四态行，Hermes 是唯一写者）
DATA/content/style.md       文案风格与硬性格式
DATA/pending/<date>/        已生成待存：meta.json + note.md
DATA/results/<date>.json    Windows 回传：date/title/exit_code/meaning/log_tail
DATA/archive/<date>/        已对账归档（含 result.json）
```

- 解释器固定 `/usr/bin/python3`（系统解释器）。不用 `hermes-agent/venv/bin/python`，它在 terminal 里会触发 lifecycle guard 的 `embedded null byte` 报错。
- **一条终端命令只做一件事**：不用 `&&` `|` `;` `for` 串联；要跑多条就分多次调用。
- 改 `topics.md`、写 `meta.json` / `note.md`：先用 `write_file` 写出完整文件，再执行后续命令；不要用 shell 拼接 heredoc 或 `sed -i` 改中文。
- 读 `topics.md`、`results/*.json`、`meta.json` 这类含中文的 UTF-8 无 BOM 文件：`read_file` 可能误判为二进制，遇到就改用 `/usr/bin/python3`（`open(p, encoding="utf-8")`）读，不要因此跳过对账。
- **只写 `DATA` 目录，绝不写 `SKILL_DIR`**；不碰浏览器、不调 CDP/PowerShell。
- 日期口径：`TZ=Asia/Shanghai date +%F`，与 `validate_draft.py` 一致。
- 目录移动：`mv ~/xhs-daily-draft/pending/<date> ~/xhs-daily-draft/archive/`。
- 合规背景见 `references/compliance.md`；需要给用户解释"为什么只能暂存"时读它。

## Workflow

严格按序执行。任何一步判定"停止"，就直接回报，不进入下一步。

### 1. 对账（先于一切）

读 `DATA/results/` 下的每个 `*.json`（字段：`date`、`exit_code`、`meaning`、`log_tail`），按 `date` 在 `topics.md` 找对应的 `- [~]` 行：

- `exit_code == 0` → 改为 `- [x] N. 选题（<date> 已存草稿）`
- `exit_code == 3` → 改为 `- [!] N. 选题（<date> 结果未知：已点暂存，需人工到草稿箱确认）`
- 其它 → 改为 `- [!] N. 选题（<date> 失败：<meaning；再摘 log_tail 最后一条带"失败/原因/错误"的行>）`

然后用 `write_file` 重写 `topics.md`（只改命中的行，其余行原样），再逐个归档：

- `mv DATA/pending/<date> DATA/archive/`（`pending/<date>` 存在时）
- `mv DATA/results/<date>.json DATA/archive/<date>/result.json`

两个边界：results 文件的 `date` 在 `topics.md` 找不到 `- [~]` 行 → 孤儿结果，同样移到 `archive/<date>/result.json`，回报里提一句；`- [~]` 行既没有对应 `pending/<date>/` 也没有 `results/<date>.json` → 上次运行中断，回退为 `- [ ]`，回报里说明。

**熔断检查**（满足任一 → 停止，不生成，向用户报告）：

- `topics.md` 存在 `- [!]` 行：列出选题与原因。用户确认后由用户（或在用户明确要求下由本 Skill）把该行改成 `- [x]`（人工已确认存上）或 `- [ ]`（允许重新生成）；本 Skill 不自行清除。
- `pending/` 存在修改时间超过 48 小时的目录：Windows 侧接力可能没跑，提示用户检查 Windows 的 `drafts\<date>\result.json` 与 `logs\`。

### 2. 预检（同日幂等）

- `DATA/content/style.md` 与 `DATA/content/topics.md` 可读；读不到 → 停止，报告路径。
- 取 `<today>`；`pending/`、`archive/`、`results/` 任一出现 `<today>`，或 `topics.md` 已有带 `<today>` 的 `[x]` / `[~]` 行（例如本地版手动跑过）→ 今天已处理，直接回报"今日草稿已在流程中"，**不重复生成**。
- 只有用户在本次请求里明确要求"测试接力链路，忽略同日限制"时才可跳过上一条，并在回报与 `note.md` 里注明"测试稿"。

### 3. 选题

- 取 `topics.md`「清单」里**第一条** `- [ ]` 行。
- 没有 → 停止，请用户在「新增选题」区补充；**不自造选题**。
- 选中后**立即**用 `write_file` 重写 `topics.md`：该行改为 `- [~] N. 选题（<today> 已生成，待存草稿）`，其余行原样。先改状态再写稿，防止中途失败后明天重选同一条。

### 4. 写稿

按 `style.md` 的人设、结构、语气写。硬性格式：

| 字段 | 限制 |
|---|---|
| `title` | ≤ 20 字 |
| `body` | ≤ 1000 字，纯文本，不用 Markdown |
| `description` | ≤ 100 字，3~5 个 `#话题` |

`meta.json` 固定结构：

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

- `contentType` 固定 `笔记含AI合成内容`（创作页"内容类型声明"下拉原文，法规要求，见 compliance.md）。
- `saveDraft` 固定 `true`；`images` 固定 `[]`（Hermes 侧不配图，用户可在 09:00 前于 Windows 侧改本地副本加图）。
- 用 `write_file` 写到 `DATA/pending/<today>/meta.json`，UTF-8 **无 BOM**。

### 5. 校验门（硬）

```text
/usr/bin/python3 ~/.hermes/skills/content-creation/xhs-daily-draft/scripts/validate_draft.py ~/xhs-daily-draft/pending/<today>/meta.json
```

- exit 0 → 进入下一步。warnings（标题党、敏感领域词）尽量顺手消掉。
- exit 1 → 按 `errors` 逐条改正，用 `write_file` 重写 `meta.json`，**再跑一次**。
- 第二次仍非 0（或 exit 2：文件不是合法 JSON）→ `rm -r DATA/pending/<today>`，`topics.md` 该行回退为 `- [ ]`，停止并把 errors 原样报告。

### 6. 落盘 note.md

写 `DATA/pending/<today>/note.md`：标题、正文、话题、三字段字数、校验结果，末尾附「发布前自查」清单（与 compliance.md 一致）：

```text
发布前自查
- [ ] "内容类型声明"仍是「笔记含AI合成内容」
- [ ] "原创声明"开关状态符合预期
- [ ] 通读一遍：没有编造的数据、经历、用户评价
- [ ] 不含外链、联系方式、二维码
```

### 7. 回报

标题 / 话题 / 三字段字数 / 校验结果（exit 0），并说明：09:00 由 Windows 侧把它推进创作页暂存，存完后本 Skill 下次运行会自动把该选题标为已存。失败时如实说失败在哪一步、原因、需要用户做什么。

## Business Rules

- **只生成不发布**：不调用浏览器/CDP/PowerShell，不点「发布」，不改脚本去点。
- `content/topics.md` 只有本 Skill 写；`results/` 只读（消费后移动，不改内容）。
- 已生成的 `pending/<date>/meta.json` 不许改：要改就删目录重新生成，或用户在 Windows 侧改本地副本。
- 每天最多一篇；单次运行失败不自动重试超过 1 次；不批量、不做矩阵号、不做评论/点赞自动化。
- `contentType` 必须是 `笔记含AI合成内容`（《人工智能生成合成内容标识办法》第十条：用户发布生成合成内容应主动声明并使用平台标识功能）。
- 禁止外链、联系方式、二维码、搬运他人原文；避开医疗、荐股、法律意见、升学政策。

## Failure Handling

| 情况 | 处理 |
|---|---|
| `style.md` / `topics.md` 读不到 | 停止，报告路径 |
| 没有 `- [ ]` 选题 | 停止，请用户在「新增选题」区补充 |
| 校验两次不过 | 删 `pending/<today>`，`topics.md` 回退 `- [ ]`，报告 errors |
| 存在 `- [!]` | 停止生成，列出失败项与原因，等用户处置 |
| `pending/` 有超 48h 目录 | 停止生成，提示检查 Windows 接力任务与日志 |
| 写文件失败 | 停止，报告路径；不要改写到 `SKILL_DIR` |

## Completion Criteria

- [ ] 对账完成：`results/` 已全部消费，`topics.md` 标记与之一致，`pending/`、`results/` 已归档。
- [ ] 预检确认今天未生成过，或已明确回报"今日已处理"。
- [ ] 选中行已改为 `- [~]`，其余行原样。
- [ ] `validate_draft.py` exit 0。
- [ ] `pending/<today>/meta.json`（无 BOM）与 `note.md` 已落盘。
- [ ] 没有写 Skill 目录、没有碰浏览器、没有发布。
- [ ] 回报含标题、话题、字数、校验结果与下一步说明。
