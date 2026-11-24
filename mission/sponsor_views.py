"""Public, one-page sponsor briefs generated only from published Wagtail content.

The brief is *not* an approved fundraising offer or proof of delivered impact.
It does not accept payments or solicit personal data directly.
"""
from urllib.parse import urlencode

from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.utils.text import slugify
from django.views.decorators.http import require_GET

from .models import CampaignPage, Enquiry
from wagtail.models import Site


@require_GET
def sponsor_campaign_brief(request, campaign_id):
    campaign = get_object_or_404(CampaignPage.objects.live().public(), pk=campaign_id)
    # Never show pages originating under a different Wagtail site root.
    site = Site.find_for_request(request)
    if (not site or not campaign.path.startswith(site.root_page.path)
            or not campaign.get_url(request=request)):
        raise Http404("Campaign not published on this site")

    source = request.GET.get("src", "")
    valid_sources = {code for code, _ in Enquiry.SOURCE_CHOICES}
    if source not in valid_sources:
        source = "unattributed"
    campaign_tag = ("initiative-" + slugify(campaign.slug))[:80]
    query = urlencode({
        "project": campaign.pk,
        "src": source,
        "campaign": campaign_tag,
    })
    context = {
        "campaign": campaign,
        "canonical_campaign_url": request.build_absolute_uri(
            campaign.get_url(request=request)
        ),
        "partner_href": "/partner-with-us/?" + query + "#partner-enquiry",
        "giving_approved": campaign.ready_for_giving,
        "source": source,
    }
    response = render(request, "mission/sponsor_campaign_brief.html", context)
    response["Cache-Control"] = "public, max-age=120"
    # The campaign's canonical Wagtail page is the SEO target, avoiding
    # duplicate brief pages in search.
    response["X-Robots-Tag"] = "noindex, follow"
    return response
