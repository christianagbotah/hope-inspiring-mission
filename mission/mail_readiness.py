"""Read-only email handoff and sender-identity hints for the private dashboard.

A successful SMTP call is not proof of inbox delivery. DNS queries are NOT
performed during visitor/admin page rendering.
"""
from email.utils import parseaddr

from django.conf import settings

from .mail_config import delivery_enabled


def email_readiness_for_site(hostname):
    organization_domain = (hostname or "").lower().strip().rstrip(".")
    if organization_domain.startswith("www."):
        organization_domain = organization_domain[4:]
    sender = parseaddr(settings.DEFAULT_FROM_EMAIL)[1].lower()
    sender_domain = sender.rsplit("@", 1)[-1] if "@" in sender else ""
    aligned = bool(
        sender_domain and (
            sender_domain == organization_domain
            or sender_domain.endswith("." + organization_domain)
        )
    )
    local_handoff = (settings.EMAIL_HOST or "").strip().lower() in (
        "127.0.0.1", "::1", "[::1]", "localhost"
    )
    return {
        "outbound_enabled": delivery_enabled(),
        "sender_domain": sender_domain,
        "organization_domain": organization_domain,
        "sender_matches_organization": aligned,
        "local_handoff": local_handoff,
        "sender_review_needed": not aligned,
        "transport_note": (
            "The website hands mail to its local server; the server's external "
            "TLS policy and recipient inbox placement require separate checks."
            if local_handoff else
            "The external SMTP hop and recipient inbox placement need verification."
        ),
    }
