#!/usr/bin/env python3
"""Read-only public DNS inventory for Hope Inspiring Mission email handover.

This script does not send mail, modify DNS or claim inbox delivery. SPF, DKIM
and DMARC publication are controlled by the authorised domain/mailbox owner.
Only the fixed organisation domain is queried; no private keys are inspected.
"""
import argparse
import json
import shutil
import subprocess

DOMAIN = "hopeinspiringmission.org"


def lookup(name, record_type, *, runner=subprocess.run):
    if name not in (DOMAIN, "_dmarc." + DOMAIN) or record_type not in ("TXT", "MX"):
        raise ValueError("Unapproved DNS query")
    result = runner(
        ["dig", "+time=3", "+tries=1", "+short", name, record_type],
        capture_output=True, text=True, timeout=8, check=False,
    )
    if result.returncode:
        raise RuntimeError("DNS query failed")
    return [line.strip().strip('"') for line in result.stdout.splitlines() if line.strip()]


def assess(spf_records, mx_records, dmarc_records):
    # SPF must have one effective policy; two SPF records cause PermError.
    spf = [row for row in spf_records if row.lower().startswith("v=spf1")]
    dmarc = [row for row in dmarc_records if row.lower().startswith("v=dmarc1")]
    return {
        "domain": DOMAIN,
        "mx_present": bool(mx_records),
        "spf_policy_count": len(spf),
        "spf_status": "single_policy" if len(spf) == 1 else (
            "missing" if not spf else "multiple_conflicting_policies"
        ),
        "dmarc_status": "present" if len(dmarc) == 1 else (
            "missing" if not dmarc else "multiple_conflicting_policies"
        ),
        "dkim_status": "unverified_requires_provider_selector",
        "external_inbox_delivery": "not_tested",
        "notes": [
            "An SPF record alone does not prove alignment or message delivery.",
            "DKIM requires the actual approved provider selector; none is guessed.",
            "DMARC existence does not prove enforcement or message alignment.",
            "MX existence does not prove inbound or outbound mailbox delivery.",
            "No DNS, SMTP or mailbox changes were made.",
        ],
        "read_only": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--domain", default=DOMAIN)
    args = parser.parse_args()
    if args.domain != DOMAIN:
        parser.error("Only the authorised fixed Hope Mission domain may be inspected.")
    if not shutil.which("dig"):
        parser.error("dig is required for read-only DNS lookups.")
    report = assess(
        lookup(DOMAIN, "TXT"),
        lookup(DOMAIN, "MX"),
        lookup("_dmarc." + DOMAIN, "TXT"),
    )
    print(json.dumps(report, indent=2))
    # An operational approval blocker is reported, not treated as a CI failure.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
