#!/usr/bin/env python3
"""GET-only public security-header smoke check; no authentication or writes."""
import argparse
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

HOSTS = {"hopeinspiringmission.org", "www.hopeinspiringmission.org"}
PATHS = ("/", "/contact/", "/volunteer/", "/partner-with-us/", "/admin/login/")


def validate_base(base):
    parsed = urlparse(base)
    if (parsed.scheme != "https" or parsed.hostname not in HOSTS
            or parsed.username or parsed.password or parsed.port is not None
            or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
        raise ValueError("Only the official Hope Mission HTTPS host is permitted")
    return base.rstrip("/")


def check_headers(path, headers):
    """Check meaningful protections without exposing cookies or server details."""
    normalized = {str(key).lower(): str(value).strip().lower() for key, value in headers.items()}
    get = lambda name: normalized.get(name.lower(), "")
    failures = []
    if get("x-content-type-options") != "nosniff":
        failures.append("Missing X-Content-Type-Options: nosniff")
    if get("x-frame-options") not in ("deny", "sameorigin"):
        failures.append("Missing anti-framing header")
    if get("referrer-policy") not in (
        "strict-origin-when-cross-origin", "no-referrer", "same-origin", "strict-origin"
    ):
        failures.append("Missing privacy-preserving Referrer-Policy")
    csp = get("content-security-policy")
    if "object-src 'none'" not in csp or "frame-ancestors 'none'" not in csp:
        failures.append("CSP missing object/frame restrictions")
    if path == "/admin/login/":
        cache = get("cache-control")
        if "no-store" not in cache or "private" not in cache:
            failures.append("Admin login must use private, no-store caching")
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="https://www.hopeinspiringmission.org")
    parser.add_argument("--timeout", type=float, default=12)
    args = parser.parse_args()
    try:
        base = validate_base(args.base)
    except ValueError as exc:
        parser.error(str(exc))
    if not 1 <= args.timeout <= 30:
        parser.error("Timeout must be between 1 and 30 seconds")
    issues = []
    results = []
    for path in PATHS:
        request = Request(
            base + path, method="GET",
            headers={"User-Agent": "HopeMissionReadOnlySecurityAudit/1.0"},
        )
        try:
            with urlopen(request, timeout=args.timeout) as response:
                status = response.status
                failures = check_headers(path, response.headers)
                if status != 200:
                    failures.append(f"Unexpected HTTP {status}")
        except HTTPError as exc:
            status = exc.code
            failures = [f"Unexpected HTTP {status}"]
        except (URLError, TimeoutError, OSError) as exc:
            status = "unreachable"
            failures = [f"Request failed: {type(exc).__name__}"]
        results.append({"path": path, "status": status, "issues": failures})
        issues.extend(f"{path}: {item}" for item in failures)
    print(json.dumps({
        "base": base, "read_only": True, "paths_checked": len(results),
        "issue_count": len(issues), "issues": issues, "checks": results,
    }, indent=2))
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
