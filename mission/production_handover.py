"""Aggregate-only owner handover checks for the existing private Growth dashboard.

Never sends mail, performs DNS lookups, makes payments, generates MFA
secrets, approves organisations, or creates synthetic visitors/enquiries.
Human acceptance cannot be inferred from a green deployment.
"""
from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import DatabaseError

from .mail_readiness import email_readiness_for_site
from .models import Enquiry, SiteIdentity


def _owner_mfa_counts():
    """Return aggregate device counts without identities or OTP secrets."""
    if not (
        bool(getattr(settings, "HIM_ADMIN_MFA_ENABLED", False))
        and apps.is_installed("django_otp.plugins.otp_totp")
    ):
        return None
    try:
        devices = apps.get_model("otp_totp", "TOTPDevice").objects.filter(
            confirmed=True, user__is_active=True,
            user__is_superuser=True,
        )
        return devices.values("user_id").distinct().count()
    except (DatabaseError, LookupError):
        # The migration may still be pending on a controlled rollout.
        return None


def production_handover_for_site(site):
    """Private, site-scoped action list: counts and safe admin links only."""
    identity = SiteIdentity.for_site(site)
    mail = email_readiness_for_site(site.hostname)
    mfa_enabled = bool(getattr(settings, "HIM_ADMIN_MFA_ENABLED", False))
    mfa_required = bool(getattr(settings, "HIM_ADMIN_MFA_REQUIRED", False))
    enrolled_owners = _owner_mfa_counts()
    open_leads = Enquiry.objects.exclude(stage__in=("won", "closed"))
    unassigned_count = open_leads.filter(assigned_to__isnull=True).count()
    unscheduled_count = open_leads.filter(follow_up_on__isnull=True).count()

    if not mfa_enabled:
        mfa_status = "Enrollment not enabled"
    elif enrolled_owners is None:
        mfa_status = "Authenticator migrations or configuration need review"
    elif enrolled_owners == 0:
        mfa_status = "Enrollment available — owner action required"
    elif not mfa_required:
        mfa_status = "Owner enrolled — test recovery before enforcement"
    else:
        mfa_status = "Mandatory MFA enabled — verify staff recovery"

    giving_approved = sum(bool(v) for v in (
        identity.paypal_approved,
        identity.cashapp_approved,
        identity.zelle_approved,
    ))
    mail_status = (
        "Sending disabled — configure transport"
        if not mail["outbound_enabled"] else
        "Sender review and real inbox receipt outstanding"
        if mail["sender_review_needed"] else
        "Transport configured — real inbox receipt outstanding"
    )
    if giving_approved:
        giving_status = (
            f"{giving_approved} provider channel(s) marked approved — "
            "confirm real settlement and receipts"
        )
    else:
        giving_status = "No real giving destination approved"

    rows = [
        {
            "title": "Administrator MFA",
            "status": mfa_status,
            "action": "Open authenticator setup" if mfa_enabled
                      else "Review administrator access",
            "href": "/admin/2fa/devices/new" if mfa_enabled
                    else "/admin/",
            "guidance": (
                "The owner must enroll using their own device and test "
                "new-session sign-in and lost-device recovery. Neither "
                "enrollment nor enforcement proves recovery acceptance."
            ),
        },
        {
            "title": "Organisational email",
            "status": mail_status,
            "action": "Review email readiness",
            "href": "#email-notification-readiness",
            "guidance": (
                "Confirm the approved sender, SPF, provider-specific DKIM, "
                "DMARC and an explicitly authorised inbox test. SMTP handoff "
                "is not evidence of delivery."
            ),
        },
        {
            "title": "Donation receiving accounts",
            "status": giving_status,
            "action": "Review verified payment destinations",
            "href": "/admin/settings/mission/siteidentity/",
            "guidance": (
                "An authorised treasurer must verify the account holder, "
                "destination, settlement, receipts and campaign purpose. "
                "Never enable giving based on a sample URL."
            ),
        },
        {
            "title": "Enquiry follow-up",
            "status": (
                f"{unassigned_count} unassigned; "
                f"{unscheduled_count} without a follow-up date"
            ),
            "action": "Open response desk",
            "href": "/admin/growth/#enquiry-response-desk",
            "guidance": (
                "Review genuine enquiries, assign staff and record real "
                "contact evidence. Do not manufacture test responses."
            ),
        },
        {
            "title": "Editorial acceptance",
            "status": "Owner review required",
            "action": "Open editorial workspace",
            "href": "/admin/editorial/",
            "guidance": (
                "Staff should review historical dates, programme claims, "
                "photo rights and page preview/publish workflows."
            ),
        },
    ]
    return {
        "rows": rows,
        "pending_owner_acceptance": True,
        "mfa_integration_enabled": mfa_enabled,
        "mfa_required": mfa_required,
        "enrolled_owner_count": enrolled_owners,
        "approved_giving_channel_count": giving_approved,
        "active_editor_count": get_user_model().objects.filter(
            is_active=True, is_staff=True
        ).count(),
        "open_enquiry_count": open_leads.count(),
    }
