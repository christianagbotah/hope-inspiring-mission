"""Public, site-isolated and privacy-conscious website search.

Only already-published, unrestricted pages from the current Wagtail Site may
appear. Visitor-entered search terms are never used for analytics or logging.
"""
from django.http import Http404
from django.template.response import TemplateResponse
from django.views.decorators.http import require_GET
from wagtail.models import Page, Site

MAX_QUERY_LENGTH = 100
PAGE_SIZE = 10


@require_GET
def search(request):
    site = Site.find_for_request(request)
    if site is None:
        raise Http404("No website is configured for this host")

    raw_query = request.GET.get("query", "")
    query = raw_query.strip()[:MAX_QUERY_LENGTH]
    has_query = len(query) >= 2
    # Search only this site's live, unrestricted Wagtail pages. Do not include
    # other sites, unpublished drafts, password-protected or login-only pages.
    if has_query:
        found = (
            Page.objects.descendant_of(site.root_page, inclusive=True)
            .live().public().search(query)
        )
    else:
        found = Page.objects.none()

    from django.core.paginator import Paginator
    page_obj = Paginator(found, PAGE_SIZE).get_page(request.GET.get("page"))
    results = []
    for item in page_obj.object_list:
        url = item.get_url(request=request)
        if url is None:
            continue
        specific = item.specific
        results.append({
            "title": specific.title,
            "url": url,
            "description": (
                specific.search_description
                or getattr(specific, "summary", "")
                or getattr(specific, "intro", "")
            )[:240],
            "type": str(specific._meta.verbose_name),
        })

    response = TemplateResponse(request, "search/search.html", {
        "search_query": query,
        "query_too_short": bool(query) and not has_query,
        "query_truncated": len(raw_query.strip()) > MAX_QUERY_LENGTH,
        "search_results": results,
        "page_obj": page_obj,
        "suppress_analytics": True,
    })
    # Query strings can contain personal information typed by visitors.
    # Never send them to analytics, referrer destinations or shared caches.
    response["Cache-Control"] = "private, no-store"
    response["Referrer-Policy"] = "no-referrer"
    response["X-Robots-Tag"] = "noindex, nofollow, noarchive"
    return response
