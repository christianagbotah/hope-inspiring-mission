#!/usr/bin/env python3
"""Read-only HTTP smoke test for Hope Inspiring Mission.

GET-only public checks. Never import Django, create enquiries, modify database
records, clear rate limits or send emails. Safe for GitHub Actions and laptops.
"""
import argparse
import json
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

PUBLIC_PATHS = (
    "/", "/healthz/", "/projects/", "/causes/", "/team/", "/news/",
    "/gallery/", "/contact/", "/volunteer/", "/partner-with-us/",
    "/donate/", "/privacy-policy/", "/search/", "/sitemap.xml", "/robots.txt",
    "/admin/login/",
)
FORMS = ("/contact/", "/volunteer/", "/partner-with-us/")


class FormParser(HTMLParser):
    """Count only visible markup, not POST to a live server."""
    def __init__(self):
        super().__init__()
        self.enquiry_forms = 0

    def handle_starttag(self, tag, attrs):
        properties = dict(attrs)
        if tag == "form" and properties.get("action") == "/api/contact/":
            self.enquiry_forms += 1


class SearchParser(HTMLParser):
    """Catch a blank search route that returns HTTP 200 without usable UI."""
    def __init__(self):
        super().__init__()
        self.main_count = 0
        self.search_forms = 0
        self.query_inputs = 0

    def handle_starttag(self, tag, attrs):
        props = dict(attrs)
        if tag == "main" and props.get("id") == "main":
            self.main_count += 1
        if (tag == "form" and props.get("action") == "/search/"
                and props.get("method", "").lower() == "get"):
            self.search_forms += 1
        if tag == "input" and props.get("name") == "query":
            self.query_inputs += 1


def fetch(base, path, timeout):
    req = Request(
        base + path,
        headers={"User-Agent": "HopeMissionReadOnlyQACheck/1.0"},
        method="GET",
    )
    try:
        with urlopen(req, timeout=timeout) as response:
            return response.status, response.headers.get("Content-Type", ""), response.read()
    except HTTPError as exc:
        return exc.code, exc.headers.get("Content-Type", ""), b""


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", default="https://www.hopeinspiringmission.org")
    cli.add_argument("--timeout", type=float, default=12)
    args = cli.parse_args()
    base = args.base.rstrip("/")
    parsed = urlparse(base)
    if parsed.scheme != "https" or parsed.hostname not in (
        "hopeinspiringmission.org", "www.hopeinspiringmission.org",
        "hope-staging.163.245.212.15.sslip.io",
    ) or parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        cli.error("Only HTTPS for the designated Hope Mission hostnames is permitted.")
    if not 1 <= args.timeout <= 30:
        cli.error("--timeout must be between 1 and 30 seconds.")
    rows = []
    failures = []
    for path in PUBLIC_PATHS:
        try:
            status, content_type, body = fetch(base, path, args.timeout)
            rows.append({"path": path, "status": status})
            if status != 200:
                failures.append(f"{path}: HTTP {status}, expected 200")
            if path in FORMS and status == 200:
                parser = FormParser()
                parser.feed(body.decode("utf-8", errors="replace"))
                if "text/html" not in content_type or parser.enquiry_forms != 1:
                    failures.append(
                        f"{path}: missing or duplicate public enquiry form"
                    )
            if path == "/search/" and status == 200:
                parser = SearchParser()
                parser.feed(body.decode("utf-8", errors="replace"))
                if ("text/html" not in content_type or parser.main_count != 1
                        or parser.search_forms != 1 or parser.query_inputs != 1):
                    failures.append(
                        f"{path}: usable public search interface is missing"
                    )
        except (URLError, TimeoutError, OSError) as exc:
            failures.append(f"{path}: request failed ({type(exc).__name__})")
            rows.append({"path": path, "status": "unreachable"})
    print(json.dumps({
        "base": base,
        "paths_checked": len(rows),
        "checks": rows,
        "issue_count": len(failures),
        "issues": failures,
        "read_only": True,
    }, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
