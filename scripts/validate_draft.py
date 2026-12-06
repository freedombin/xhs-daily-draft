#!/usr/bin/env python3
"""小红书长文草稿 meta.json 硬校验（纯标准库；ECS 的 /usr/bin/python3 与 Windows 均可跑）。

用法：
    python3 validate_draft.py <meta.json> [--date YYYY-MM-DD] [--json]
    python3 validate_draft.py --selftest

检查项（任一不过即失败，exit 1）：
    必填键齐全；title ≤ 20、body ≤ 1000、description ≤ 100（按码点计，中文一字算一）
    description 含 3~5 个 #话题
    body 行首无 # - * >，且不含 ** 与三反引号（小红书不渲染 Markdown，会原样显示）
    无外链 / 域名 / 微信号 / QQ / 手机号 / 其它平台账号 / 引流话术
    contentType == "笔记含AI合成内容"；saveDraft is True；images == []
    date == 今天（Asia/Shanghai；--date 可指定，用于复核旧稿）
    文件无 UTF-8 BOM
标题党、浮夸称呼、绝对化用语、敏感领域词只给 warning，不影响结果。

退出码：0=通过；1=不通过；2=用法或文件错误
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

TITLE_MAX, BODY_MAX, DESC_MAX = 20, 1000, 100
TAG_MIN, TAG_MAX = 3, 5
AI_CONTENT_TYPE = "笔记含AI合成内容"
REQUIRED = ("date", "title", "body", "description", "images", "saveDraft", "contentType")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TAG_RE = re.compile(r"#([^\s#，。！？、,.!?;；:：]+)")
# 行首的 Markdown 标题 / 无序列表 / 引用
MARKDOWN_LINE_RE = re.compile(r"^\s*(#{1,6}\s|[-*+]\s|>)", re.M)

# 硬拦：引流 / 联系方式 / 外链（style.md 第六节 + 平台会限流甚至封号）
FORBIDDEN = [
    (re.compile(r"https?://", re.I), "外链"),
    (re.compile(r"\.(com|cn|net|org|top|xyz|cc|io)(/|\s|$)", re.I), "域名"),
    (re.compile(r"(微信|weixin|wx|vx|v信|威信)\s*[:：号]?\s*[A-Za-z0-9_-]{5,}", re.I), "微信号"),
    (re.compile(r"qq\s*[:：号]?\s*\d{5,}", re.I), "QQ号"),
    (re.compile(r"(公众号|抖音号|b站号|淘宝店|闲鱼号)\s*[:：]?\s*[A-Za-z0-9_-]{3,}", re.I), "其它平台账号"),
    (re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"), "手机号"),
    (re.compile(r"(?<![增追添叠掺补])加我|私信我|私聊我|二维码|(扫码|扫一扫).{0,8}(领|进|加|关|私)"), "引流话术"),
]

# 仅警告：标题党 / 浮夸称呼 / 绝对化用语
CLICKBAIT = re.compile(r"震惊|必看|99%的人都不知道|建议收藏|史上最|最强|第一|唯一|顶级|家人们|集美们|宝子们")
# 仅警告：敏感领域
SENSITIVE = re.compile(r"医疗|疗效|处方|治病|荐股|涨停|股票代码|法律意见|升学|高考")


def shanghai_today():
    """Asia/Shanghai 的今天。没有 tzdata（Windows 裸 Python）时退化为固定 +8；1991 年后无夏令时，结果一致。"""
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("Asia/Shanghai")
    except Exception:
        tz = dt.timezone(dt.timedelta(hours=8))
    return dt.datetime.now(tz).strftime("%Y-%m-%d")


def validate(raw, expect_date=None):
    """raw = meta.json 的字节内容；返回 (errors, warnings, stats)。"""
    errors, warnings, stats = [], [], {}
    if raw.startswith(b"\xef\xbb\xbf"):
        errors.append("文件带 UTF-8 BOM：下游按 UTF-8 无 BOM 读取，请重新写出")
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except UnicodeDecodeError as e:
        return [f"不是合法 UTF-8：{e}"], [], stats
    except json.JSONDecodeError as e:
        return [f"不是合法 JSON：{e}"], [], stats
    if not isinstance(data, dict):
        return ["顶层必须是 JSON 对象"], [], stats

    missing = [k for k in REQUIRED if k not in data]
    if missing:
        return ["缺少必填键：" + ", ".join(missing)], [], stats
    for k in ("date", "title", "body", "description", "contentType"):
        if not isinstance(data.get(k), str):
            errors.append(f"{k} 必须是字符串")
    if errors:
        return errors, warnings, stats

    title, body, desc = data["title"].strip(), data["body"].strip(), data["description"].strip()
    limits = {"title": TITLE_MAX, "body": BODY_MAX, "description": DESC_MAX}
    for name, val in (("title", title), ("body", body), ("description", desc)):
        stats[f"{name}_chars"] = len(val)
        if not val:
            errors.append(f"{name} 为空")
        elif len(val) > limits[name]:
            errors.append(f"{name} 超长：{len(val)} > {limits[name]}")

    tags = TAG_RE.findall(desc)
    stats["tags"] = tags
    if not TAG_MIN <= len(tags) <= TAG_MAX:
        errors.append(f"description 需要 {TAG_MIN}~{TAG_MAX} 个 #话题，当前 {len(tags)} 个")

    if MARKDOWN_LINE_RE.search(body):
        errors.append("body 行首出现 Markdown 符号（# - * >），小红书不渲染，会原样显示")
    if "**" in body or "```" in body:
        errors.append("body 含 Markdown 加粗（**）或代码块（```）")

    text = f"{title}\n{body}\n{desc}"
    for pat, label in FORBIDDEN:
        m = pat.search(text)
        if m:
            errors.append(f"含{label}：{m.group(0)!r}")

    if data["contentType"] != AI_CONTENT_TYPE:
        errors.append(f"contentType 必须是「{AI_CONTENT_TYPE}」，当前 {data['contentType']!r}")
    if data["saveDraft"] is not True:
        errors.append("saveDraft 必须是 true（只存草稿）")
    if data["images"] != []:
        errors.append("images 必须是 []（Hermes 侧不配图）")

    d = data["date"]
    if not DATE_RE.match(d):
        errors.append(f"date 格式应为 YYYY-MM-DD，当前 {d!r}")
    else:
        try:
            dt.date.fromisoformat(d)
        except ValueError:
            errors.append(f"date 不是合法日期：{d!r}")
    want = expect_date or shanghai_today()
    if d != want:
        errors.append(f"date 应为 {want}（Asia/Shanghai 今天），当前 {d!r}")

    m = CLICKBAIT.search(f"{title}\n{desc}")
    if m:
        warnings.append(f"标题党/浮夸/绝对化用语：{m.group(0)!r}（style.md 禁用，建议改掉）")
    m = SENSITIVE.search(text)
    if m:
        warnings.append(f"敏感领域词：{m.group(0)!r}（避开医疗/荐股/法律/升学）")
    return errors, warnings, stats


def format_report(errors, warnings, stats, path):
    lines = []
    if errors:
        lines.append(f"[XX] 不通过：{path}（{len(errors)} 项）")
        lines += [f"  - {e}" for e in errors]
    else:
        s = stats
        tags = " ".join("#" + t for t in s.get("tags", []))
        lines.append(f"[OK] 通过：{path}")
        lines.append(
            f"  标题 {s.get('title_chars')} 字 / 正文 {s.get('body_chars')} 字 / "
            f"描述 {s.get('description_chars')} 字 / 话题 {len(s.get('tags', []))} 个：{tags}"
        )
    if warnings:
        lines.append(f"[!!] 警告（{len(warnings)} 项，不影响通过）：")
        lines += [f"  - {w}" for w in warnings]
    return "\n".join(lines)


def _write(path, obj, bom=False):
    data = json.dumps(obj, ensure_ascii=False, indent=2).encode("utf-8")
    with open(path, "wb") as f:
        f.write((b"\xef\xbb\xbf" if bom else b"") + data)


def selftest():
    """内置一好一坏 + 一个带 BOM 的样例，全部符合预期才 exit 0。供部署后验证。"""
    today = shanghai_today()
    good = {
        "date": today,
        "title": "把每天的笔记变成固定流程",
        "body": "以前我每天发内容全凭心情。\n\n后来我改了四件事。\n\n1. 先把选题固定下来。\n\n2. 把写和存分开。\n\n流程顺了之后，写不写反而不是最难的。",
        "description": "把每天想发内容，变成一个固定流程。#内容创作 #效率工具 #自律",
        "images": [],
        "saveDraft": True,
        "visibility": "private",
        "contentType": AI_CONTENT_TYPE,
        "sourceType": "",
        "original": "true",
        "session": "xhs-draft",
    }
    bad = dict(
        good,
        title="这个标题明显超过了二十个字肯定会被拦下来的那种",
        body="**加粗**\n\n- 列表项\n\n看这里 https://example.com/x\n\n加我微信 abc_12345",
        description="#只有一个话题",
        contentType="",
        images=["a.jpg"],
        saveDraft="true",
        date="2020-01-01",
    )
    ok = True
    with tempfile.TemporaryDirectory() as td:
        p_good, p_bad, p_bom = (os.path.join(td, n) for n in ("good.json", "bad.json", "bom.json"))
        _write(p_good, good)
        _write(p_bad, bad)
        _write(p_bom, good, bom=True)

        errors, warnings, stats = validate(open(p_good, "rb").read())
        if errors:
            ok = False
            print("selftest: 好样例不应报错：", errors)
        if warnings:
            ok = False
            print("selftest: 好样例不应有警告：", warnings)
        if len(stats.get("tags", [])) != 3:
            ok = False
            print("selftest: 好样例应识别 3 个话题，实际", stats.get("tags"))

        errors, _, _ = validate(open(p_bad, "rb").read())
        joined = "\n".join(errors)
        for word in ("title 超长", "Markdown", "外链", "引流话术", "话题", "contentType", "saveDraft", "images", "date 应为"):
            if word not in joined:
                ok = False
                print(f"selftest: 坏样例应命中「{word}」，实际 errors：", errors)

        errors, _, _ = validate(open(p_bom, "rb").read())
        if not any("BOM" in e for e in errors):
            ok = False
            print("selftest: 带 BOM 的样例应报 BOM 错误，实际", errors)

        errors, _, _ = validate(open(p_good, "rb").read(), expect_date="2000-01-01")
        if not any("date 应为 2000-01-01" in e for e in errors):
            ok = False
            print("selftest: --date 覆盖应生效，实际", errors)

    print("selftest OK（好样例通过 / 坏样例 9 类全命中 / BOM 被拦 / --date 生效）" if ok else "selftest FAILED")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description="小红书草稿 meta.json 硬校验")
    ap.add_argument("path", nargs="?", help="meta.json 路径")
    ap.add_argument("--date", help="期望日期 YYYY-MM-DD（默认 Asia/Shanghai 今天）")
    ap.add_argument("--json", action="store_true", help="机器可读输出")
    ap.add_argument("--selftest", action="store_true", help="内置样例自检")
    args = ap.parse_args()

    if args.selftest:
        return selftest()
    if not args.path:
        print("需要 meta.json 路径，或用 --selftest", file=sys.stderr)
        ap.print_usage(sys.stderr)
        return 2
    if args.date and not DATE_RE.match(args.date):
        print(f"--date 格式应为 YYYY-MM-DD：{args.date!r}", file=sys.stderr)
        return 2
    try:
        with open(args.path, "rb") as f:
            raw = f.read()
    except OSError as e:
        print(f"[XX] 读不到文件：{e}")
        return 2

    errors, warnings, stats = validate(raw, args.date)
    if args.json:
        print(json.dumps({"ok": not errors, "errors": errors, "warnings": warnings, "stats": stats}, ensure_ascii=False, indent=2))
    else:
        print(format_report(errors, warnings, stats, args.path))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
