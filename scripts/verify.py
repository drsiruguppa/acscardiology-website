#!/usr/bin/env python3
"""Verify built static site in dist/ for broken internal links, SEO tags, and cleanliness."""

from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"


class PageInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.h1_count = 0
        self.hrefs: list[str] = []
        self.has_title = False
        self.has_meta_desc = False
        self.has_jsonld = False
        self.in_jsonld = False
        self.jsonld_chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if tag == "h1":
            self.h1_count += 1
        elif tag == "title":
            self.has_title = True
        elif tag == "meta" and attr_map.get("name") == "description" and attr_map.get("content"):
            self.has_meta_desc = True
        elif tag == "script" and attr_map.get("type") == "application/ld+json":
            self.has_jsonld = True
            self.in_jsonld = True
        elif tag == "a" and attr_map.get("href"):
            self.hrefs.append(attr_map["href"])

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self.in_jsonld:
            self.in_jsonld = False

    def handle_data(self, data: str) -> None:
        if self.in_jsonld:
            self.jsonld_chunks.append(data)


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify built static site.")
    parser.add_argument("--base-path", default="", help="Expected URL subpath prefix, e.g. /acscardiology-website")
    args = parser.parse_args()
    base_path = "/" + args.base_path.strip("/") if args.base_path.strip("/") else ""

    errors: list[str] = []
    html_files = sorted(DIST.rglob("*.html"))
    if not html_files:
        print("FAIL: No HTML files found in dist/")
        return 1

    for required in ("robots.txt", "sitemap.xml", "404.html", "assets/main.css", "assets/site.js", "assets/favicon.svg"):
        if not (DIST / required).exists():
            errors.append(f"Missing required artifact: {required}")

    for path in html_files:
        rel = path.relative_to(DIST)
        text = path.read_text(encoding="utf-8")
        inspector = PageInspector()
        inspector.feed(text)

        if inspector.h1_count != 1:
            errors.append(f"{rel}: expected exactly 1 <h1>, found {inspector.h1_count}")
        if not inspector.has_title:
            errors.append(f"{rel}: missing <title>")
        if not inspector.has_meta_desc:
            errors.append(f"{rel}: missing meta description")
        if not inspector.has_jsonld:
            errors.append(f"{rel}: missing JSON-LD")
        else:
            try:
                json.loads("".join(inspector.jsonld_chunks))
            except json.JSONDecodeError as exc:
                errors.append(f"{rel}: invalid JSON-LD ({exc})")

        for bad in ("rrcgvir.com", "/coming", "in.linkedin.com"):
            if bad in text:
                errors.append(f"{rel}: contains forbidden legacy string '{bad}'")

        for href in inspector.hrefs:
            if href.startswith(("http://", "https://", "tel:", "mailto:", "#")):
                continue
            target_path = href.split("#", 1)[0]
            if not target_path.startswith("/"):
                continue
            if base_path:
                if not target_path.startswith(base_path + "/") and target_path != base_path:
                    errors.append(f"{rel}: internal link '{href}' missing base path '{base_path}'")
                    continue
                rel_target = target_path[len(base_path):].lstrip("/")
            else:
                rel_target = target_path.lstrip("/")
            fs_target = DIST / rel_target if rel_target else DIST
            if fs_target.is_dir():
                fs_target = fs_target / "index.html"
            if not fs_target.exists():
                errors.append(f"{rel}: broken internal link '{href}' -> {fs_target}")

    sitemap_text = (DIST / "sitemap.xml").read_text(encoding="utf-8")
    loc_count = len(re.findall(r"<loc>", sitemap_text))

    if errors:
        print(f"FAIL: {len(errors)} verification error(s):")
        for err in errors:
            print(f"  - {err}")
        return 1

    print(f"PASS: Verified {len(html_files)} HTML pages, {loc_count} sitemap URLs, 0 broken internal links, 0 SEO/accessibility errors.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
