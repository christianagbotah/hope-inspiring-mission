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


def collect_media_paths(parser, root, page_path, domain):
    """Collect every same-host media image, including responsive and social images."""
    sources = []
    for img in parser.images:
        for name in ("src", "data-src"):
            if img.get(name):
                sources.append(img[name])
        for name in ("srcset", "data-srcset"):
            for entry in img.get(name, "").split(","):
                parts = entry.strip().split()
                if parts:
                    sources.append(parts[0])
    for name in ("og:image", "twitter:image"):
        sources.extend(parser.metas.get(name, []))
    paths = set()
    for source in sources:
        parsed = urlparse(urljoin(root + page_path, source))
        if parsed.netloc == domain and parsed.path.startswith("/media/"):
            paths.add(parsed.path)
    return paths


def check_media_asset(root, path, domain):
    """GET one byte of a first-party image so audit bandwidth stays small."""
    request = Request(
        root + path,
        headers={"User-Agent": "HopeMissionQAAudit/1.0", "Range": "bytes=0-0"},
    )
    for attempt in range(3):
        try:
            with urlopen(request, timeout=15) as response:
                if urlparse(response.geturl()).netloc != domain:
                    return "media redirected to a different host"
                if response.status not in (200, 206):
                    return f"media HTTP {response.status}"
                if not response.headers.get("Content-Type", "").lower().startswith("image/"):
                    return "media response is not an image"
                if not response.read(1):
                    return "media response is empty"
                return None
        except HTTPError as ex:
            return f"media HTTP {ex.code}"
        except (URLError, TimeoutError, OSError):
            if attempt == 2:
                return "media request failed after retries"
            time.sleep(0.3 * (attempt + 1))


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--base", default="https://hope-staging.163.245.212.15.sslip.io")
    cli.add_argument("--max-pages", type=int, default=100)
    cli.add_argument("--max-media", type=int, default=300)
    cli.add_argument("--allow-indexing", action="store_true")
    args = cli.parse_args()
    root = args.base.rstrip("/")
    domain = urlparse(root).netloc
    pending = deque(["/"])
    visited = set()
    issues = []
    page_count = 0
    media_assets = set()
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
            media_assets.update(collect_media_paths(parser, root, path, domain))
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
    if args.max_media < 1:
        issues.append("Media audit requires --max-media to be at least 1")
    if len(media_assets) > args.max_media:
        issues.append(
            f"Media audit incomplete: {len(media_assets)} images exceed --max-media {args.max_media}"
        )
    media_checked = 0
    for image_path in sorted(media_assets)[:max(args.max_media, 0)]:
        media_checked += 1
        error = check_media_asset(root, image_path, domain)
        if error:
            issues.append(f"{image_path}: {error}")
    if schema_count != 1:
        issues.append(f"Homepage NGO structured data count is {schema_count}, expected 1")
    print(json.dumps(
        {"pages_audited": page_count, "media_references": len(media_assets),
         "media_checked": media_checked, "ngo_schema": schema_count,
         "issue_count": len(issues), "issues": issues[:50]},
        indent=2
    ))
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
