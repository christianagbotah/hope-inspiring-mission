"""A self-service outreach toolkit for mission staff.

No external APIs, audience scraping or posting automatically. Links are
prepared from the site's *real* published pages and marked as marketing tags.
"""
from urllib.parse import urlencode, quote

from django.contrib.auth.decorators import user_passes_test
from django.shortcuts import render
from django.utils.text import slugify
from wagtail.models import Site

from .models import CampaignPage, ProgramPage, ArticlePage, ImpactStoryPage

CHANNELS = (
    ("whatsapp", "WhatsApp"),
    ("facebook", "Facebook"),
    ("linkedin", "LinkedIn"),
    ("email", "Email"),
    ("qr", "QR / printed"),
)


def outreach_links(root: str, destination: str, campaign: str, *, project_id=None):
    """Build tagged links without cookie or persistent visitor profiling."""
    # For a published campaign, preserve the actual Wagtail project ID so
    # the partnership form can associate enquiries with the right programme.
    # This is not a commitment, transaction or proof of sponsorship.
    query_base = {"campaign": campaign}
    if project_id is not None:
        query_base["project"] = str(project_id)
    return [
        {
            "channel": label,
            "code": code,
            "url": root + destination + "?" + urlencode({
                "src": code, **query_base
            }),
        }
        for code, label in CHANNELS
    ]


@user_passes_test(
    lambda user: user.is_active and user.is_superuser,
    login_url="/admin/login/"
)
def outreach_toolkit(request):
    site = Site.find_for_request(request) or Site.objects.get(is_default_site=True)
    root = "https://" + site.hostname
    # Do not display editorial content from a second site sharing this database.
    root_path = site.root_page.path
    active = [
        CampaignPage.objects.live().public().filter(path__startswith=root_path).order_by("title")[:15],
        ProgramPage.objects.live().public().filter(path__startswith=root_path).order_by("title")[:15],
        ArticlePage.objects.live().public().filter(path__startswith=root_path).order_by("-first_published_at")[:10],
        ImpactStoryPage.objects.live().public().filter(path__startswith=root_path).order_by("title")[:10],
    ]
    cards = []
    for pages in active:
        for page in pages:
            if not page.get_url(request=request):
                continue
            public_url = request.build_absolute_uri(page.get_url(request=request))
            campaign_tag = ("initiative-" + (slugify(page.slug) or str(page.pk)))[:80]
            summary = (page.summary or "").strip()
            # No fundraising totals, promised benefits or unapproved outcomes.
            message = (
                "Learn about " + page.title + " at Hope Inspiring Mission. "
                + (summary[:175] + " " if summary else "")
                + public_url
            )
            cards.append({
                "title": page.title,
                "type": page.__class__.__name__.replace("Page", ""),
                "public_url": public_url,
                "message": message,
                "tag": campaign_tag,
                "links": outreach_links(
                    root, "/partner-with-us/", campaign_tag,
                    project_id=page.pk if isinstance(page, CampaignPage) else None,
                ),
                "share_whatsapp": "https://wa.me/?text=" + quote(message, safe=""),
                "share_linkedin": "https://www.linkedin.com/sharing/share-offsite/?url="
                    + quote(public_url, safe=""),
                "sponsor_brief_url": root + "/sponsor/campaign/" + str(page.pk) + "/"
                    if isinstance(page, CampaignPage) else None,
                "approved_to_fundraise": bool(getattr(page, "ready_for_giving", False)),
                "is_campaign": isinstance(page, CampaignPage),
            })

    context = {
        "outreach_sections": [
            {"name": "Find a partner or corporate sponsor",
             "description": "Share an invitation to discuss programme sponsorship, skills and institutional support.",
             "links": outreach_links(root, "/partner-with-us/", "general-partner-outreach")},
            {"name": "Recruit volunteers",
             "description": "Invite people to describe their skills, availability and preferred areas of service.",
             "links": outreach_links(root, "/volunteer/", "volunteer-recruitment")},
            {"name": "Invite a general enquiry",
             "description": "Share the contact form with people who have a question or collaboration proposal.",
             "links": outreach_links(root, "/contact/", "mission-contact")},
        ],
        "page_title": "Outreach Toolkit",
        "cards": cards,
        "site_hostname": site.hostname,
        "general_partner_links": outreach_links(
            root, "/partner-with-us/", "general-partner-outreach"
        ),
        "volunteer_links": outreach_links(
            root, "/volunteer/", "volunteer-recruitment"
        ),
        "contact_links": outreach_links(
            root, "/contact/", "mission-contact"
        ),
    }
    response = render(request, "mission/admin/outreach_toolkit.html", context)
    response["Cache-Control"] = "private, no-store"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response
