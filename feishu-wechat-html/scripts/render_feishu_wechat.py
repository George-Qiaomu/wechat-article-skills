#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fetch a Feishu Docx document and render George's WeChat HTML package."""

from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import mimetypes
import os
from pathlib import Path
import re
import subprocess
import sys
from datetime import datetime
from zoneinfo import ZoneInfo
import xml.etree.ElementTree as ET


BODY_STYLE = "font-family:'Noto Sans SC','PingFang SC','Microsoft YaHei',-apple-system,BlinkMacSystemFont,sans-serif;font-size:{body_px}px;color:#3D3A35;line-height:2.05;margin:0 0 22px;word-break:break-word;overflow-wrap:break-word;"
H2_STYLE = "font-family:'Noto Serif SC','Songti SC',STSong,Georgia,serif;font-size:{title_px}px;font-weight:700;line-height:1.55;color:#A8813C;margin:0 0 24px;word-break:break-word;overflow-wrap:break-word;"
H3_STYLE = "font-family:'Noto Serif SC','Songti SC',STSong,Georgia,serif;font-size:17px;font-weight:700;line-height:1.65;color:#14120F;margin:0 0 16px;word-break:break-word;overflow-wrap:break-word;"
NUMBER_STYLE = "font-family:'JetBrains Mono','SF Mono',Menlo,Consolas,monospace;font-size:{number_px}px;font-weight:400;line-height:1.2;letter-spacing:2px;color:#C9A03D;margin:0 0 8px;word-break:break-word;overflow-wrap:break-word;"
CAPTION_STYLE = "font-family:'Noto Sans SC','PingFang SC','Microsoft YaHei',-apple-system,BlinkMacSystemFont,sans-serif;font-size:12px;color:#8C877E;text-align:center;line-height:1.7;margin:8px 0 24px;word-break:break-word;overflow-wrap:break-word;"
STRONG_STYLE = "color:#14120F;font-weight:600;"
EM_STYLE = "font-style:italic;color:#8C877E;"
COPY_SCRIPT = r"""
'use strict';
const sample = document.getElementById('sample');
const status = document.getElementById('status');
function selectSample() { const range = document.createRange(); range.selectNodeContents(sample); const selection = window.getSelection(); selection.removeAllRanges(); selection.addRange(range); }
function payload() { return { html: sample.innerHTML, text: sample.innerText }; }
function legacyCopy(data) {
  selectSample(); let eventHandled = false;
  function onCopy(event) { if (!event.clipboardData) return; event.preventDefault(); event.clipboardData.setData('text/html', data.html); event.clipboardData.setData('text/plain', data.text); eventHandled = true; }
  document.addEventListener('copy', onCopy);
  let ok = false;
  try { ok = document.execCommand('copy'); } catch (error) { /* Keep selection for manual copy. */ }
  finally { document.removeEventListener('copy', onCopy); }
  return ok && eventHandled;
}
async function copySample() {
  const data = payload(); let ok = false;
  if (navigator.clipboard?.write && typeof ClipboardItem !== 'undefined') {
    try { await navigator.clipboard.write([new ClipboardItem({ 'text/html': new Blob([data.html], { type: 'text/html' }), 'text/plain': new Blob([data.text], { type: 'text/plain' }) })]); ok = true; }
    catch (error) { /* Fall back to a rich-text copy event, never plain-text only. */ }
  }
  if (!ok) ok = legacyCopy(data);
  if (ok) status.textContent = '富文本已复制。请到公众号新草稿的空白正文中普通 ⌘V。';
  else { selectSample(); status.textContent = '浏览器未允许自动复制。正文已选中，请按 ⌘C，再去公众号正文 ⌘V。'; }
}
document.getElementById('copy').addEventListener('click', () => copySample().catch(() => { selectSample(); status.textContent = '请按 ⌘C 手动复制已选中的正文，再到公众号正文粘贴。'; }));
document.getElementById('select').addEventListener('click', () => { selectSample(); status.textContent = '只选中了排版正文。请按 ⌘C，再到公众号空白正文普通 ⌘V。'; });
document.getElementById('copy-title').addEventListener('click', async () => {
  const title = document.getElementById('article-title'); const result = document.getElementById('title-status');
  try { await navigator.clipboard.writeText(title.innerText); result.textContent = ' 已复制标题。'; }
  catch { const range = document.createRange(); range.selectNodeContents(title); const selection = window.getSelection(); selection.removeAllRanges(); selection.addRange(range); result.textContent = ' 标题已选中，请按 ⌘C。'; }
});
document.getElementById('width').addEventListener('click', () => {
  const narrow = document.body.classList.toggle('narrow');
  document.getElementById('width').textContent = narrow ? '恢复宽屏预览' : '看手机宽度';
  document.getElementById('width').setAttribute('aria-pressed', String(narrow));
});
""".strip()


def run_json(command: list[str], cwd: Path) -> dict:
    env = os.environ.copy()
    env.update({"LARKSUITE_CLI_NO_UPDATE_NOTIFIER": "1", "LARKSUITE_CLI_NO_SKILLS_NOTIFIER": "1"})
    proc = subprocess.run(command, cwd=cwd, env=env, text=True, capture_output=True)
    if proc.returncode:
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(command)}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Command returned non-JSON output: {' '.join(command)}\n{proc.stdout}\n{proc.stderr}") from exc
    if payload.get("ok") is not True:
        raise RuntimeError(f"Lark operation failed: {json.dumps(payload, ensure_ascii=False, indent=2)}")
    return payload


def clean(value: str | None) -> str:
    return re.sub(r"\s+", " ", (value or "").replace("\u00a0", " ")).strip()


def plain(node: ET.Element) -> str:
    return clean("".join(node.itertext()))


def safe_filename(value: str, index: int, used: set[str]) -> str:
    base = Path(value or f"image-{index + 1:02d}.bin").name
    base = re.sub(r"[^\w.\-]+", "-", base, flags=re.UNICODE).strip("-") or f"image-{index + 1:02d}.bin"
    candidate = f"{index + 1:02d}-{base}"
    suffix = 2
    while candidate in used:
        candidate = f"{index + 1:02d}-{suffix}-{base}"
        suffix += 1
    used.add(candidate)
    return candidate


def chinese_number(value: str) -> int | None:
    digits = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
    if value.isdigit():
        number = int(value)
        return number if 0 < number < 100 else None
    if value == "十":
        return 10
    if "十" in value:
        left, right = value.split("十", 1)
        tens = digits.get(left, 1) if left else 1
        ones = digits.get(right, 0) if right else 0
        number = tens * 10 + ones
        return number if 0 < number < 100 else None
    return digits.get(value)


def chapter_parts(text: str) -> tuple[str, str] | None:
    match = re.match(r"^([零〇一二两三四五六七八九十\d]{1,3})[、.．]\s*(.+)$", text)
    if not match:
        return None
    number = chinese_number(match.group(1))
    return (f"{number:02d}", match.group(2)) if number else None


def inline(node: ET.Element, markdown: bool = False) -> str:
    def escaped(text: str | None) -> str:
        value = (text or "").replace("\u00a0", " ")
        return value if markdown else html.escape(value, quote=True)

    result = escaped(node.text)
    for child in list(node):
        content = inline(child, markdown)
        tag = child.tag.lower()
        if tag in {"b", "strong"}:
            result += f"**{content}**" if markdown else f'<strong style="{STRONG_STYLE}">{content}</strong>'
        elif tag in {"em", "i"}:
            result += f"*{content}*" if markdown else f'<em style="{EM_STYLE}">{content}</em>'
        elif tag == "a":
            href = child.attrib.get("href", "")
            result += f"[{content}]({href})" if markdown else f'<a href="{html.escape(href, quote=True)}" style="color:#806027;text-decoration:underline;">{content}</a>'
        else:
            raise ValueError(f"Unsupported inline tag: {tag}")
        result += escaped(child.tail)
    return result


def normalize_tags(tags: list[str]) -> list[str]:
    normalized: list[str] = []
    for item in tags:
        for candidate in re.split(r"[,，\s]+", item.strip()):
            if candidate:
                tag = candidate if candidate.startswith("#") else f"#{candidate}"
                if tag not in normalized:
                    normalized.append(tag)
    return normalized


def preview_page(title: str, body: str, media: list[dict], stamp: str, revision: str, settings: dict) -> str:
    asset_links = "".join(
        f'<li><a href="{html.escape(item["file"], quote=True)}" download>图片 {i + 1}：{html.escape(item["name"])}</a></li>'
        for i, item in enumerate(media)
    )
    title_html = html.escape(title)
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title_html} · 公众号复制版</title><style>
*{{box-sizing:border-box}}body{{margin:0;color:#39362f;background:#fff;font:14px/1.7 -apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif}}main{{max-width:712px;margin:24px auto;padding:0 16px 40px}}.controls{{padding:4px 0 20px}}h1{{font-size:22px;margin:0 0 8px}}.controls p{{margin:6px 0}}.stamp{{font-size:12px;color:#756d60}}.buttons{{display:flex;gap:10px;flex-wrap:wrap;margin:14px 0 8px}}button{{font:inherit;font-weight:600;padding:10px 16px;border:1px solid #a8813c;border-radius:6px;background:#a8813c;color:white;cursor:pointer}}button.secondary{{color:#806027;background:transparent}}button:focus-visible,a:focus-visible{{outline:3px solid #79663e;outline-offset:3px}}#status{{min-height:24px;color:#655029}}#sample{{max-width:100%;margin:0 auto}}.narrow #sample{{width:390px}}footer{{border-top:1px solid #ddd;margin-top:20px;padding-top:12px;color:#686258;font-size:13px}}footer p{{margin:7px 0}}a{{color:#876229}}.label{{font-size:12px;color:#766f61;margin:10px 0}}details{{border:1px solid #e1dfda;padding:10px 14px;margin:12px 0}}summary{{cursor:pointer;font-weight:600}}li{{margin:7px 0}}.article-title{{font-weight:600;padding:10px 12px;border-left:2px solid #a8813c;user-select:all}}.preview-tools{{display:flex;justify-content:space-between;align-items:center;gap:10px;border-bottom:1px solid #e1dfda}}.preview-tools button{{padding:5px 10px;font-size:12px}}
</style></head><body><main><div class="controls"><h1>飞书文章 · 公众号富文本复制版</h1><p>已应用暖金刊读样式。<b>正文复制区没有背景属性。</b></p><p class="stamp">飞书读取时间：{html.escape(stamp)}（北京时间） · 版本 {html.escape(str(revision))}</p><div class="buttons"><button id="copy">复制整篇排版正文</button><button class="secondary" id="select">选中正文，手动 ⌘C</button></div><div id="status" role="status" aria-live="polite">请粘贴到公众号新草稿的空白正文中：普通 ⌘V，不要使用“粘贴为纯文本”。</div><details><summary>文章总标题 · 单独填入公众号标题栏</summary><p class="article-title" id="article-title">{title_html}</p><button class="secondary" id="copy-title">复制文章总标题</button><span id="title-status" role="status" aria-live="polite"></span></details><details><summary>{len(media)} 张飞书原图已内嵌</summary><p>图片已放回原文位置。若某张图未随复制进公众号，可从下列链接单独下载后上传。</p><ol>{asset_links}</ol></details><details><summary>复制与样式边界</summary><p>正文 {settings["bodyFontPx"]}px；章节标题 {settings["titleFontPx"]}px；独立数字行 {settings["chapterNumberFontPx"]}px；资料来源 {settings["sourcesFontPx"]}px。复制区不包含按钮或脚本。</p><p>粘贴后请保存草稿，再用手机浅色和深色模式各预览一次。</p></details></div><div class="preview-tools"><div class="label">下方正文为唯一复制范围</div><button id="width" class="secondary" aria-pressed="false">看手机宽度</button></div><div id="sample">{body}</div><footer><p>本页不会修改飞书或公众号草稿，也不会自动发布。</p><p><a href="article.md" download>下载 Markdown 备份</a> · <a href="article-body.html" download>下载干净正文 HTML</a>。</p></footer></main><script>{COPY_SCRIPT}</script></body></html>'''


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Feishu Docx URL")
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--tag", action="append", default=[], help="Repeat for each article-specific tail tag")
    parser.add_argument("--body-px", type=int, default=16)
    parser.add_argument("--title-px", type=int, default=23)
    parser.add_argument("--number-px", type=int, default=26)
    parser.add_argument("--sources-px", type=int, default=10)
    parser.add_argument("--sources-heading", default="主要资料来源")
    parser.add_argument("--identity", choices=["bot", "user"], default="bot")
    args = parser.parse_args()

    out = args.output_dir.expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    assets = out / "assets"
    assets.mkdir(exist_ok=True)
    fetched = run_json(["lark-cli", "docs", "+fetch", "--doc", args.url, "--as", args.identity, "--detail", "full", "--format", "json"], out)
    document = fetched["data"]["document"]
    xml_text = document["content"]
    # Feishu returns an XML fragment with several top-level blocks, not one
    # document element. Wrap it only for parsing; the wrapper is not rendered.
    root = ET.fromstring(f"<root>{xml_text}</root>")

    media: list[dict] = []
    used_names: set[str] = set()
    for index, image_node in enumerate(root.iter("img")):
        token = image_node.attrib.get("src") or image_node.attrib.get("token")
        if not token:
            raise ValueError(f"Image {index + 1} is missing its media token")
        name = safe_filename(image_node.attrib.get("name", ""), index, used_names)
        relative = f"assets/{name}"
        run_json(["lark-cli", "docs", "+media-download", "--token", token, "--output", relative, "--as", args.identity, "--format", "json"], out)
        data = (out / relative).read_bytes()
        if not data:
            raise ValueError(f"Image {index + 1} downloaded as an empty file")
        mime = image_node.attrib.get("mime") or mimetypes.guess_type(name)[0] or "application/octet-stream"
        item = {
            "file": relative,
            "name": image_node.attrib.get("name") or name,
            "mime": mime,
            "alt": image_node.attrib.get("alt", ""),
            "caption": clean(image_node.attrib.get("caption", "")),
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        }
        media.append(item)
        keep_id = image_node.attrib.get("id")
        image_node.attrib.clear()
        if keep_id:
            image_node.set("id", keep_id)
        image_node.set("src", relative)

    for node in root.iter():
        for key in list(node.attrib):
            allowed = key == "id" or (node.tag == "img" and key == "src") or (node.tag == "a" and key == "href")
            if not allowed:
                del node.attrib[key]

    body_style = BODY_STYLE.format(body_px=args.body_px)
    source_style = body_style.replace(f"font-size:{args.body_px}px", f"font-size:{args.sources_px}px").replace("line-height:2.05", "line-height:1.8").replace("color:#3D3A35", "color:#14120F")
    source_heading_style = H2_STYLE.format(title_px=args.sources_px).replace("line-height:1.55", "line-height:1.8").replace("color:#A8813C", "color:#14120F")
    title_style = H2_STYLE.format(title_px=args.title_px)
    number_style = NUMBER_STYLE.format(number_px=args.number_px)
    tags = normalize_tags(args.tag)
    blocks: list[str] = []
    markdown: list[str] = []
    expected: list[str] = []
    headings: list[dict] = []
    mapping: list[dict] = []
    title = ""
    image_index = 0
    in_sources = False

    children = list(root)
    for node in children:
        tag = node.tag.lower()
        text = plain(node)
        block_id = node.attrib.get("id")
        if tag == "title":
            title = text
            continue
        if tag == "hr":
            continue
        if tag in {"h1", "h2", "h3"}:
            is_sub = tag == "h3"
            parts = None if is_sub else chapter_parts(text)
            number, display = parts if parts else ("", text)
            in_sources = display == args.sources_heading
            heading_style = source_heading_style if in_sources else H3_STYLE if is_sub else title_style
            margin = 8 if in_sources else 16 if is_sub else 24
            heading_style = re.sub(r"margin:[^;]+;", f"margin:0 0 {margin}px;", heading_style)
            number_html = f'<p style="{number_style}">{number}</p>' if number else ""
            output_tag = "h3" if is_sub else "h2"
            blocks.append(f'<section style="padding:42px 0 0;box-sizing:border-box;text-align:left;">{number_html}<{output_tag} style="{heading_style}text-align:left;">{html.escape(display)}</{output_tag}></section>')
            if number:
                markdown.append(f"## {number}")
                expected.append(number)
            markdown.append(f"{'###' if is_sub else '##'} {display}")
            expected.append(display)
            headings.append({"blockId": block_id, "sourceLevel": tag, "outputLevel": output_tag, "sourceTitle": text, "number": number, "title": display})
            continue
        if tag == "img":
            item = media[image_index]
            data = (out / item["file"]).read_bytes()
            uri = f'data:{item["mime"]};base64,{base64.b64encode(data).decode("ascii")}'
            alt = item["alt"] or item["caption"] or item["name"]
            blocks.append(f'<section style="text-align:center;margin:6px 0 0;box-sizing:border-box;"><img src="{uri}" alt="{html.escape(alt, quote=True)}" style="display:block;width:100%;max-width:100%;height:auto;border-radius:6px;margin:0 auto;box-sizing:border-box;" /></section>')
            markdown_alt = alt.replace("]", "\\]")
            markdown.append(f'![{markdown_alt}]({item["file"]})')
            if item["caption"]:
                blocks.append(f'<p style="{CAPTION_STYLE}">{html.escape(item["caption"])}</p>')
                markdown.append(f'*{item["caption"]}*')
                expected.append(item["caption"])
            mapping.append({"blockId": block_id, "type": "image", "file": item["file"], "caption": item["caption"]})
            image_index += 1
            continue
        if tag not in {"p", "ul", "ol"}:
            raise ValueError(f"Unsupported block tag: {tag}")
        items = [node] if tag == "p" else list(node)
        if tag != "p" and any(item.tag.lower() != "li" for item in items):
            raise ValueError(f"Unsupported child inside {tag}")
        for index, item_node in enumerate(items):
            item_text = plain(item_node)
            if not item_text:
                continue
            marker = "• " if tag == "ul" else f"{index + 1}. " if tag == "ol" else ""
            style = source_style if in_sources else body_style
            if marker:
                gap = 6 if in_sources else 10
                style = re.sub(r"margin:0 0 \d+px;", f"margin:0 0 {gap}px;", style) + "padding-left:18px;text-indent:-18px;"
            marker_color = "#14120F" if in_sources else "#A8813C"
            marker_html = f'<span style="color:{marker_color};">{html.escape(marker)}</span>' if marker else ""
            blocks.append(f'<p style="{style}text-align:left;">{marker_html}{inline(item_node).strip()}</p>')
            visible = marker + item_text
            expected.append(visible)
            markdown.append(marker + inline(item_node, True).strip())
            mapping.append({"blockId": item_node.attrib.get("id"), "type": "list-item" if marker else "paragraph", "text": item_text, "marker": marker})

    if tags:
        tag_text = " ".join(tags)
        tag_style = body_style.replace(f"font-size:{args.body_px}px", "font-size:12px").replace("line-height:2.05", "line-height:1.8").replace("margin:0 0 22px", "margin:18px 0 0").replace("color:#3D3A35", "color:#14120F")
        rendered = " ".join(f'<span style="color:#14120F;">{html.escape(tag)}</span>' for tag in tags)
        blocks.append(f'<p style="{tag_style}text-align:left;">{rendered}</p>')
        markdown.append(tag_text)
        expected.append(tag_text)
        mapping.append({"blockId": None, "type": "tail-tags", "text": tag_text, "tags": tags})

    if not title:
        raise ValueError("Document title is missing")
    if image_index != len(media):
        raise ValueError("Not every source image was rendered")
    body = f'<section style="padding:24px 18px;box-sizing:border-box;text-align:left;">{"".join(blocks)}</section>'
    forbidden = ["background", "--weui", "&nbsp;", "\u00a0", "text-align:justify", "white-space:pre", "\n", "\r"]
    if any(item in body for item in forbidden):
        raise ValueError("Copied body contains a forbidden styling or whitespace construct")

    settings = {"bodyFontPx": args.body_px, "titleFontPx": args.title_px, "chapterNumberFontPx": args.number_px, "sourcesFontPx": args.sources_px, "sourcesHeading": args.sources_heading, "sourcesColor": "#14120F", "tailTagsColor": "#14120F"}
    fetched_at = datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y/%m/%d %H:%M:%S")
    revision = str(document.get("revision_id", "unknown"))
    snapshot = {"revision": revision, "fetchedAt": datetime.now(ZoneInfo("UTC")).isoformat(), "sourceUrl": args.url, "xml": ET.tostring(root, encoding="unicode"), "media": media}
    manifest = {"sourceUrl": args.url, "revision": revision, "title": title, "headings": headings, "mapping": mapping, "media": media, "expectedText": expected, "settings": settings, "tailTags": tags}
    validation = {"result": "PENDING", "revision": revision, "title": title, "headings": len(headings), "images": len(media), "chapterNumbers": [item["number"] for item in headings if item["number"]], "tailTags": tags, **settings, "externalWrites": False, "liveWechatTest": "NOT_PERFORMED"}
    files = {
        "source-snapshot.json": json.dumps(snapshot, ensure_ascii=False, indent=2),
        "manifest.json": json.dumps(manifest, ensure_ascii=False, indent=2),
        "validation.json": json.dumps(validation, ensure_ascii=False, indent=2),
        "article-body.html": body,
        "article-title.txt": title,
        "article.md": f'# {title}\n\n' + "\n\n".join(markdown) + "\n",
        "article-body.txt": "\n\n".join(expected),
        "index.html": preview_page(title, body, media, fetched_at, revision, settings),
    }
    for name, content in files.items():
        (out / name).write_text(content, encoding="utf-8")
    print(json.dumps({"outputDir": str(out), "title": title, "revision": revision, "images": len(media), "status": "RENDERED"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        raise
