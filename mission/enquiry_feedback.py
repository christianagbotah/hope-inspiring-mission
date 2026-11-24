"""Render a recoverable, site-scoped form error without storing private drafts.

The visitor stays on a public Wagtail page with their entries safely escaped
in the HTML response. We never place form contents in URLs, cache, or logs.
"""
from django.http import HttpResponse
from django.shortcuts import render
from wagtail.models import Site

from .models import ContactPage, PartnershipPage, VolunteerPage


PAGES = {
    "contact": ContactPage,
    "volunteer": VolunteerPage,
    "partnership": PartnershipPage,
}
VISIBLE_FIELDS = (
    "name", "email", "phone", "organization", "subject",
    "message", "consent", "interested_campaign",
)
FIELDS_TO_KEEP = {
    "name": 120, "email": 180, "phone": 40, "organization": 180,
    "subject": 180, "message": 4500, "consent": 3,
}
VALIDATION_FALLBACK = "Please correct the required fields."


def render_enquiry_errors(request, kind, form):
    """Keep entries on a real site page; never flash private text into a URL."""
    site = Site.find_for_request(request)
    if site is None:
        return HttpResponse(VALIDATION_FALLBACK, status=400)
    model = PAGES.get(kind)
    if model is None:
        return HttpResponse(VALIDATION_FALLBACK, status=400)
    page = model.objects.live().public().filter(
        path__startswith=site.root_page.path
    ).order_by("path").first()
    if page is None:
        return HttpResponse(VALIDATION_FALLBACK, status=400)

    context = page.get_context(request)
    values = {
        key: request.POST.get(key, "")[:limit]
        for key, limit in FIELDS_TO_KEEP.items()
    }
    errors = {
        key: str(messages[0])
        for key, messages in form.errors.items()
        if key in VISIBLE_FIELDS and messages
    }
    hidden_invalid = any(
        key in form.errors
        for key in ("referral_source", "outreach_campaign")
    )
    context.update({
        "enquiry_form_values": values,
        "enquiry_form_errors": errors,
        "enquiry_form_has_errors": True,
        "enquiry_form_hidden_reset": hidden_invalid,
        # Never reflect tampered hidden referral values into the resubmission.
        "enquiry_form_source": form.cleaned_data.get("referral_source") or "unattributed",
        "enquiry_form_campaign_tag": form.cleaned_data.get("outreach_campaign") or "",
    })
    if kind == "partnership":
        # Re-select only campaigns in this Wagtail site's published list.
        allowed_campaigns = context.get("sponsorable_campaigns", ())
        selected = form.cleaned_data.get("interested_campaign")
        selected = next((campaign for campaign in allowed_campaigns
                         if selected is not None and campaign.pk == selected.pk), None)
        context["selected_campaign_id"] = selected.pk if selected else None
        context["selected_campaign"] = selected

    response = render(request, page.template, context, status=400)
    response["Cache-Control"] = "private, no-store"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response
