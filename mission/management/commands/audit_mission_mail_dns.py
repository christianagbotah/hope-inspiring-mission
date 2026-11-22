"""Read-only external DNS check for authorised nonprofit mail setup.

A policy's existence does not prove Gmail inbox placement, DKIM signing, or
ownership of a mailbox. Never generate or publish SPF, DMARC or DKIM records
automatically.
"""
import json
import re
import subprocess
from email.utils import parseaddr

from django.conf import settings
from django.core.management.base import BaseCommand
from wagtail.models import Site


def _domain(hostname):
    value = (hostname or "").lower().strip().rstrip(".")
    return value.removeprefix("www.")


def _lookup(record_type, name):
    if not re.fullmatch(r"[a-z0-9_.-]{1,253}", name):
        return []
    try:
        proc = subprocess.run(
            ["dig", "+time=2", "+tries=1", "+short", record_type, name],
            capture_output=True, text=True, timeout=5, check=False,
        )
    except (FileNotFoundError, OSError, subprocess.TimeoutExpired):
        return []
    if proc.returncode:
        return []
    return [line.replace('" "', '').strip().strip('"')
            for line in proc.stdout.splitlines() if line.strip()]


def assess_mail_dns(organization_domain, sender_domain, lookup=_lookup):
    records = lookup("TXT", organization_domain)
    dmarc = lookup("TXT", "_dmarc." + organization_domain)
    mx = lookup("MX", organization_domain)
    sender_spf = lookup("TXT", sender_domain) if sender_domain != organization_domain else records
    sender_dmarc = lookup("TXT", "_dmarc." + sender_domain) if sender_domain != organization_domain else dmarc
    has_spf = any(x.lower().startswith("v=spf1") for x in records)
    has_dmarc = any(x.lower().startswith("v=dmarc1") for x in dmarc)
    has_sender_spf = any(x.lower().startswith("v=spf1") for x in sender_spf)
    has_sender_dmarc = any(x.lower().startswith("v=dmarc1") for x in sender_dmarc)
    return {
        "organization_domain": organization_domain,
        "outbound_sender_domain": sender_domain,
        "organization_mx_present": bool(mx),
        "organization_spf_present": has_spf,
        "organization_dmarc_present": has_dmarc,
        "sender_spf_present": has_sender_spf,
        "sender_dmarc_present": has_sender_dmarc,
        "sender_is_organization": (
            sender_domain == organization_domain
            or sender_domain.endswith("." + organization_domain)
        ),
        "needs_sender_dns_setup": not (has_spf and has_dmarc),
        "limitations": (
            "DNS lookup is read-only. SPF/DMARC presence does not verify mailbox "
            "ownership, DKIM signing, TLS between servers, delivery to inbox, "
            "or an approved sending policy."
        ),
    }


class Command(BaseCommand):
    help = "Read-only mission sender/DNS readiness check; does not send mail or change DNS."

    def add_arguments(self, parser):
        parser.add_argument("--json", action="store_true", help="Display structured results")

    def handle(self, *args, **options):
        site = Site.objects.filter(hostname="www.hopeinspiringmission.org").first()
        if not site:
            site = Site.objects.get(is_default_site=True)
        org_domain = _domain(site.hostname)
        sender = parseaddr(settings.DEFAULT_FROM_EMAIL)[1]
        sender_domain = sender.rsplit("@", 1)[-1].lower() if "@" in sender else ""
        results = assess_mail_dns(org_domain, sender_domain)
        if options["json"]:
            self.stdout.write(json.dumps(results, indent=2, sort_keys=True))
        else:
            for field, value in results.items():
                self.stdout.write(f"{field}: {value}")
