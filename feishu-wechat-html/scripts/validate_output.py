#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validate a rendered Feishu-to-WeChat output directory."""

from __future__ import annotations

import json
from html.parser import HTMLParser
from pathlib import Path
import re
import sys


class FragmentParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.capture: list[str] = []
        self.text_stack: list[list[str]] = []
        self.visible: list[str] = []
        self.images = 0
        self.embedded_images = 0
        self.styles: list[tuple[str, str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag in {"p", "h2", "h3"}:
            self.capture.append(tag)
            self.text_stack.append([])
            self.styles.append((tag, values.get("style", ""), ""))
        if tag == "img":
            self.images += 1
            if (values.get("src") or "").startswith("data:"):
                self.embedded_images += 1

    def handle_endtag(self, tag: str) -> None:
        if self.capture and self.capture[-1] == tag:
            text = re.sub(r"\s+", " ", "".join(self.text_stack.pop())).strip()
            self.capture.pop()
            self.visible.append(text)
            prior_tag, style, _ = self.styles[-1]
            self.styles[-1] = (prior_tag, style, text)

    def handle_data(self, data: str) -> None:
        for bucket in self.text_stack:
            bucket.append(data)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: validate_output.py <output-directory>")
    out = Path(sys.argv[1]).expanduser().resolve()
    required = ["index.html", "article-body.html", "article-title.txt", "article.md", "article-body.txt", "source-snapshot.json", "manifest.json", "validation.json", "assets"]
    for name in required:
        require((out / name).exists(), f"Missing required artifact: {name}")

    body = (out / "article-body.html").read_text(encoding="utf-8")
    page = (out / "index.html").read_text(encoding="utf-8")
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    validation_path = out / "validation.json"
    validation = json.loads(validation_path.read_text(encoding="utf-8"))
    parser = FragmentParser()
    parser.feed(body)

    require(parser.visible == manifest["expectedText"], "Visible text or block order differs from the manifest")
    require(parser.images == len(manifest["media"]), "Image count differs from source media count")
    require(parser.embedded_images == parser.images, "Not every copied image is embedded as a data URI")
    require(f'<div id="sample">{body}</div>' in page, "Preview copy target differs from article-body.html")
    require(not re.search(r"(?:<script|<style|<iframe|<form|\sclass=|\sid=)", body, re.I), "Copied body contains executable or UI-only markup")
    require(not re.search(r"background|--weui|&nbsp;|text-align\s*:\s*justify|white-space\s*:\s*pre", body, re.I), "Copied body contains forbidden style declarations")
    require("\n" not in body and "\r" not in body, "Copied body must be a single-line fragment")

    settings = manifest["settings"]
    source_heading_label = settings.get("sourcesHeading", "主要资料来源")
    source_heading = next((item["title"] for item in manifest["headings"] if item["title"] == source_heading_label), None)
    caption_texts = {item["caption"] for item in manifest["media"] if item.get("caption")}
    list_texts = {
        f'{item.get("marker", "")}{item["text"]}'
        for item in manifest["mapping"]
        if item["type"] == "list-item"
    }
    tail_text = " ".join(manifest.get("tailTags", []))
    source_started = False
    for tag, style, text in parser.styles:
        if text == source_heading:
            source_started = True
        if re.fullmatch(r"\d{2}", text) and any(item["number"] == text for item in manifest["headings"]):
            require(f'font-size:{settings["chapterNumberFontPx"]}px' in style, f"Chapter number {text} has the wrong size")
        elif tag == "h2" and text != source_heading:
            require(f'font-size:{settings["titleFontPx"]}px' in style, f"Main title {text} has the wrong size")
        elif text == tail_text and tail_text:
            require("font-size:12px" in style, "Tail tags must use 12px")
            require("color:#14120F" in style, "Tail tags must be black")
        elif text in caption_texts:
            require("font-size:12px" in style, f"Image caption {text[:30]} has the wrong size")
        elif tag == "p":
            expected_px = settings["sourcesFontPx"] if source_started else settings["bodyFontPx"]
            require(f"font-size:{expected_px}px" in style, f"Body block {text[:30]} has the wrong size")
            if source_started:
                require("color:#14120F" in style, f"Reference block {text[:30]} must be black")
        if text == source_heading:
            require("color:#14120F" in style, "Reference heading must be black")
        if text in list_texts:
            expected_gap = 6 if source_started else 10
            require(f"margin:0 0 {expected_gap}px" in style, f"List item {text[:30]} has an oversized gap")

    validation.update({
        "result": "PASS",
        "visibleTextComparison": "PASS",
        "imageEmbedding": "PASS",
        "previewPayloadComparison": "PASS",
        "structure": "PASS",
        "liveWechatTest": "NOT_PERFORMED; paste, save, reopen, and phone preview remain the final platform check",
    })
    validation_path.write_text(json.dumps(validation, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(validation, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
