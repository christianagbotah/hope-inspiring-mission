#!/usr/bin/env python3
"""Read-only SEO and accessibility smoke audit for the deployed public site."""
import argparse
import json
import re
import sys
import time
from collections import deque
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.h1 = 0
        self.links = []
        self.images = []
        self.metas = {}
        self.canonicals = []
        self.schema_scripts = []
        self.inside_schema = False
        self.schema_content = ""

    def handle_starttag(self, tag, attrs):
        props = dict(attrs)
        if tag == "a" and props.get("href"):
            self.links.append(props["href"])
        elif tag == "img":
            self.images.append(props)
        elif tag == "h1":
            self.h1 += 1
        elif tag == "meta":
            key = props.get("property") or props.get("name")
            if key:
                self.metas.setdefault(key.lower(), []).append(props.get("content", ""))
        elif tag == "link" and props.get("rel") == "canonical":
            self.canonicals.append(props.get("href"))
        elif tag == "script" and props.get("type") == "application/ld+json":
            self.inside_schema = True
            self.schema_content = ""

    def handle_data(self, data):
        if self.inside_schema:
            self.schema_content += data

    def handle_endtag(self, tag):
        if tag == "script" and self.inside_schema:
            self.schema_scripts.append(self.schema_content)
            self.inside_schema = False


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--base", default="https://hope-staging.163.245.212.15.sslip.io")
    cli.add_argument("--max-pages", type=int, default=100)
    cli.add_argument("--allow-indexing", action="store_true")
    args = cli.parse_args()
    root = args.base.rstrip("/")
    domain = urlparse(root).netloc
    pending = deque(["/"])
    visited = set()
    issues = []
    page_count = 0
    sample_images = set()
    schema_count = 0

    def get(path):
        req = Request(root + path, headers={"User-Agent": "HopeMissionQAAudit/1.0"})
        for attempt in range(3):
            try:
                with urlopen(req, timeout=15) as response:
                    return response, response.read()
            except HTTPError:
                raise
            except (URLError, TimeoutError, OSError):
                if attempt == 2:
                    raise
                time.sleep(0.3 * (attempt + 1))

    while pending and len(visited) < args.max_pages:
        path = pending.popleft()
        if path in visited:
            continue
        visited.add(path)
        try:
            response, body = get(path)
            if response.status != 200:
                issues.append(f"{path}: HTTP {response.status}")
                continue
            if "text/html" not in response.headers.get("Content-Type", ""):
                continue
            robots_header=response.headers.get("X-Robots-Tag", "").lower()
            if not args.allow_indexing and "noindex" not in robots_header:
                issues.append(f"{path}: staging noindex header missing")
            elif args.allow_indexing and "noindex" in robots_header:
                issues.append(f"{path}: production page has a noindex header")
            parser = PageParser()
            parser.feed(body.decode("utf-8", errors="replace"))
            page_count += 1
            if parser.h1 != 1:
                issues.append(f"{path}: {parser.h1} H1 headings (expected 1)")
            for meta in ["description", "og:title", "og:description", "og:url", "twitter:card"]:
                if len(parser.metas.get(meta, [])) != 1 or not parser.metas[meta][0]:
                    issues.append(f"{path}: invalid or duplicate {meta}")
            if len(parser.canonicals) != 1:
                issues.append(f"{path}: {len(parser.canonicals)} canonical links")
            elif urlparse(parser.canonicals[0]).path != path:
                issues.append(f"{path}: canonical path mismatch: {parser.canonicals[0]}")
            for img in parser.images:
                if "alt" not in img:
                    issues.append(f"{path}: image missing alt")
                if len(sample_images) < 12:
                    src = img.get("src", "")
                    u = urlparse(urljoin(root + path, src))
                    if src and u.netloc == domain and u.path.startswith("/media/"):
                        sample_images.add(u.path)
            if path == "/":
                if not parser.metas.get("og:image") or not parser.metas.get("twitter:image"):
                    issues.append("/: homepage social preview image missing")
                for raw in parser.schema_scripts:
                    try:
                        schema = json.loads(raw)
                        if schema.get("@type") == "NGO":
                            schema_count += 1
                    except (ValueError, AttributeError):
                        issues.append("/: invalid JSON-LD structured data")
            for link in parser.links:
                url = urlparse(urljoin(root + path, link))
                if url.netloc == domain and url.path.startswith("/") and not url.path.startswith(
                    ("/admin/", "/django-admin/", "/api/", "/static/", "/media/", "/documents/", "/search/", "/cdn-cgi/", "/support/", "/sponsor/")
                ):
                    target = url.path
                    if target not in visited and target not in pending:
                        pending.append(target)
        except (HTTPError, URLError, TimeoutError, OSError) as ex:
            issues.append(f"{path}: {type(ex).__name__} {str(ex)[:120]}")
    if pending:
        issues.append(f"Crawl reached page limit ({args.max_pages}) before completing")
    for image_path in sorted(sample_images):
        try:
            response, _ = get(image_path)
            if response.status != 200:
                issues.append(f"{image_path}: media asset returned {response.status}")
        except (HTTPError, URLError, TimeoutError, OSError) as ex:
            issues.append(f"{image_path}: media asset error: {str(ex)[:120]}")
    if schema_count != 1:
        issues.append(f"Homepage NGO structured data count is {schema_count}, expected 1")
    print(json.dumps(
        {"pages_audited": page_count, "media_sample": len(sample_images),
         "ngo_schema": schema_count, "issue_count": len(issues), "issues": issues[:50]},
        indent=2
    ))
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
