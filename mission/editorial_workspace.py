"""Permission-aware Wagtail editorial launchpad for nonprofit staff.

This is a navigation and onboarding aid, not a new page builder. All editing,
preview and publishing actions remain governed by Wagtail permissions.
"""
from django.contrib.auth.decorators import user_passes_test
from django.http import Http404
from django.urls import reverse
from django.shortcuts import render
from django.views.decorators.http import require_GET
from wagtail.models import Page, Site

from .editorial_health import editorial_recommendations, PRIORITY

from .models import (
    ArticlePage, CampaignPage, EventPage, ImpactStoryPage,
    AlbumPage, ProgramPage, SectionIndexPage, TeamMemberPage,
)


# A short, section-aware creation path. Wagtail remains the authority on
# permissions, parent/child types, validation, draft review and publication.
EDITORIAL_CREATION = {
    "news": (ArticlePage, "Write news update"),
    "events": (EventPage, "Add event"),
    "programs": (ProgramPage, "Add programme"),
    "campaigns": (CampaignPage, "Create campaign draft"),
    "team": (TeamMemberPage, "Add team profile"),
    "gallery": (AlbumPage, "Create photo gallery"),
    "stories": (ImpactStoryPage, "Write impact story"),
}


@require_GET
@user_passes_test(
    lambda u: u.is_authenticated and u.is_active and u.is_staff,
    login_url="/admin/login/",
)
def editorial_workspace(request):
    site = Site.find_for_request(request)
    if site is None:
        raise Http404("No configured site")

    # Never expose a different Wagtail Site's pages, even when the database
    # is shared. A staff member sees only pages they are allowed to edit.
    query = request.GET.get("q", "").strip()[:80]
    status = request.GET.get("status", "all")
    if status not in ("all", "published", "draft", "changes", "attention"):
        status = "all"
    pages = []
    create_actions = []
    available_count = 0
    needs_attention_count = 0
    for page in Page.objects.descendant_of(
        site.root_page, inclusive=True
    ).specific().order_by("path"):
        access = page.permissions_for_user(request.user)
        if isinstance(page, SectionIndexPage) and access.can_add_subpage():
            candidate = EDITORIAL_CREATION.get(page.section_kind)
            if candidate:
                model, label = candidate
                if model.can_create_at(page):
                    create_actions.append({
                        "label": label,
                        "section": page.title,
                        "url": reverse("wagtailadmin_pages:add", args=(
                            model._meta.app_label, model._meta.model_name, page.pk,
                        )),
                    })
        if not access.can_edit():
            continue
        available_count += 1
        recommendations = editorial_recommendations(page)
        if recommendations:
            needs_attention_count += 1
        if query and query.casefold() not in page.title.casefold():
            continue
        if status == "published" and not page.live:
            continue
        if status == "draft" and page.live:
            continue
        if status == "changes" and not page.has_unpublished_changes:
            continue
        if status == "attention" and not recommendations:
            continue
        public_url = page.get_url(request=request) if page.live else None
        pages.append({
            "title": page.title,
            "page_type": str(page._meta.verbose_name).title(),
            "id": page.pk,
            "is_live": page.live,
            "has_unpublished_changes": page.has_unpublished_changes,
            "public_url": public_url,
            "edit_url": f"/admin/pages/{page.pk}/edit/",
            "last_published_at": page.last_published_at,
            "recommendations": recommendations,
            "priority": PRIORITY.get(type(page), 1) + len(recommendations) if recommendations else 0,
        })
    if status == "attention":
        pages.sort(key=lambda item: (-item["priority"], item["title"].casefold()))

    response = render(request, "mission/admin/editorial_workspace.html", {
        "pages": pages,
        "site_hostname": site.hostname,
        "query": query,
        "status": status,
        "create_actions": create_actions,
        "available_page_count": available_count,
        "needs_attention_count": needs_attention_count,
        # Wagtail settings are protected separately from page editing. Never
        # advertise a settings action to an editor who cannot change it.
        "can_manage_public_navigation": (
            request.user.is_superuser
            or request.user.has_perm("mission.change_publicnavigationsettings")
        ),
    })
    response["Cache-Control"] = "private, no-store"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response
