#!/usr/bin/env python3
"""Validate the canonical root homepage and its crawl signals."""
from html.parser import HTMLParser
from pathlib import Path
import json
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
HOME = "https://hayisalanazi.sa/"
PORTFOLIO = HOME + "portfolio/"


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.tags = []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


errors = []
html = (ROOT / "index.html").read_text(encoding="utf-8")
page = Page(html)


def need(ok, message):
    if not ok:
        errors.append(message)


need(sum(tag == "main" for tag, _ in page.tags) == 1, "homepage must contain one main landmark")
need(sum(tag == "h1" for tag, _ in page.tags) == 1, "homepage must contain one h1")
need(any(tag == "a" and attrs.get("href") == "#main" for tag, attrs in page.tags), "skip link missing")
canonicals = [attrs.get("href") for tag, attrs in page.tags if tag == "link" and attrs.get("rel") == "canonical"]
need(canonicals == [HOME], f"expected one self-canonical, got {canonicals}")
robots = " ".join(attrs.get("content", "") for tag, attrs in page.tags if tag == "meta" and attrs.get("name") == "robots").lower()
need("index" in robots and "noindex" not in robots, "root homepage must be indexable")
need(not any(tag == "meta" and attrs.get("http-equiv", "").lower() == "refresh" for tag, attrs in page.tags), "meta refresh remains")
need("location.replace" not in html, "JavaScript redirect remains")
verifications = [attrs.get("content") for tag, attrs in page.tags if tag == "meta" and attrs.get("name") == "google-site-verification"]
need(len(verifications) == 2 and all(verifications), "both Google verification tags must remain")
for path in ("ads/", "sites/", "copy/", "guides/", "about/", "samples/voiceover-course/"):
    need(any(tag == "a" and attrs.get("href") == "/portfolio/" + path for tag, attrs in page.tags), "missing navigation link: " + path)
need(any(tag == "link" and attrs.get("href") == "/portfolio/assets/css/portfolio.css" for tag, attrs in page.tags), "shared stylesheet path missing")
need(any(tag == "img" and attrs.get("src") == "/portfolio/assets/media/hayis-alanazi-640.webp" for tag, attrs in page.tags), "portrait path missing")
for forbidden in ("الحميضي", "wa.me", "whatsapp", "tel:", "ثيمات سلة", "سجل الإيداعات"):
    need(forbidden.lower() not in html.lower(), "forbidden public text: " + forbidden)

namespace = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
tree = ET.parse(ROOT / "sitemap.xml")
urls = [(node.findtext(namespace + "loc") or "").strip() for node in tree.findall(namespace + "url")]
need(len(urls) == 16 and len(urls) == len(set(urls)), "sitemap must contain sixteen unique URLs")
need(urls[0] == HOME, "root canonical must be first in sitemap")
need(PORTFOLIO not in urls, "duplicate /portfolio/ homepage remains in sitemap")
need(all(url == HOME or url.startswith(PORTFOLIO) for url in urls), "sitemap contains an unexpected host or path")

robots_text = (ROOT / "robots.txt").read_text(encoding="utf-8")
need(robots_text.count("Sitemap:") == 1, "robots.txt must announce one sitemap")
need("Sitemap: https://hayisalanazi.sa/sitemap.xml" in robots_text, "root sitemap is not announced")
manifest = json.loads((ROOT / "site.webmanifest").read_text(encoding="utf-8"))
need(manifest.get("start_url") == HOME, "manifest start_url must be root")
need(all(icon.get("src", "").startswith("/portfolio/assets/icons/") for icon in manifest.get("icons", [])), "manifest icon paths must resolve under /portfolio/")

not_found = (ROOT / "404.html").read_text(encoding="utf-8")
need("hayismohammed.github.io" not in not_found, "404 page contains the old host")
need('href="https://hayisalanazi.sa/"' in not_found, "404 page must return to the canonical homepage")

result = {"canonical": HOME, "sitemap_urls": len(urls), "errors": errors, "passed": not errors}
print(json.dumps(result, ensure_ascii=False, indent=2))
raise SystemExit(0 if result["passed"] else 1)
