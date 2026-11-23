#!/usr/bin/env python3
"""Verify that the running public Django process matches a reviewed commit.

This performs one GET of the official HTTPS /healthz/ URL. The result is an
observation, not an instruction to deploy, roll back or restart services.
"""
import argparse
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ALLOWED_HOSTS = frozenset({
    "www.hopeinspiringmission.org",
    "hopeinspiringmission.org",
})


def validate_base(base):
    parsed = urlparse(base)
    if (
        parsed.scheme != "https"
        or parsed.hostname not in ALLOWED_HOSTS
        or parsed.username is not None
        or parsed.password is not None
        or parsed.port is not None
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Only the official Hope Mission HTTPS host is permitted")
    return base.rstrip("/")


def compare_health(payload, expected):
    if not isinstance(payload, dict) or payload.get("status") != "ok":
        return False, "Health endpoint did not report ok"
    if payload.get("service") != "hope-mission-wagtail":
        return False, "Unexpected application service"
    revision = payload.get("revision")
    if not isinstance(revision, str) or not re.fullmatch(r"[a-f0-9]{40}", revision):
        return False, "Running revision is unavailable or invalid"
    if revision != expected:
        return False, "Running process revision differs from requested release"
    return True, "Running process matches requested release"


def audit(base, expected, timeout=12):
    base = validate_base(base)
    if not isinstance(expected, str) or not re.fullmatch(r"[a-f0-9]{40}", expected):
        raise ValueError("Expected revision must be a full lowercase 40-character git SHA")
    if not 1 <= timeout <= 30:
        raise ValueError("Timeout must be between 1 and 30 seconds")
    url = base + "/healthz/"
    req = Request(url, headers={"User-Agent": "HopeMissionReleaseParity/1.0"}, method="GET")
    outcome = {"base": base, "expected_revision": expected, "observed_revision": None,
               "matched": False, "read_only": True}
    try:
        with urlopen(req, timeout=timeout) as response:
            if response.status != 200:
                outcome["detail"] = f"Health endpoint returned HTTP {response.status}"
                return outcome
            # Detect redirects to a different origin before interpreting JSON.
            destination = urlparse(response.geturl())
            if destination.hostname not in ALLOWED_HOSTS or destination.scheme != "https":
                outcome["detail"] = "Health response redirected away from official HTTPS hosts"
                return outcome
            payload = json.loads(response.read(8192).decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, UnicodeError):
        outcome["detail"] = "Health endpoint unavailable or did not return valid JSON"
        return outcome
    valid, explanation = compare_health(payload, expected)
    revision = payload.get("revision") if isinstance(payload, dict) else None
    if isinstance(revision, str) and re.fullmatch(r"[a-f0-9]{40}", revision):
        outcome["observed_revision"] = revision
    outcome["matched"] = valid
    outcome["detail"] = explanation
    return outcome


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="https://www.hopeinspiringmission.org")
    parser.add_argument("--expected", required=True, help="GitHub release SHA")
    parser.add_argument("--timeout", type=float, default=12)
    args = parser.parse_args()
    try:
        result = audit(args.base, args.expected, args.timeout)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["matched"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
