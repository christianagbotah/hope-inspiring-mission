"""Permission-aware Wagtail editorial launchpad for nonprofit staff.

This is a navigation and onboarding aid, not a new page builder. All editing,
preview and publishing actions remain governed by Wagtail permissions.
"""
from django.contrib.auth.decorators import user_passes_test
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.http import require_GET
from wagtail.models import Page, Site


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
    pages = []
    available_count = 0
    for page in Page.objects.descendant_of(
        site.root_page, inclusive=True
    ).specific().order_by("path"):
        if not page.permissions_for_user(request.user).can_edit():
            continue
        available_count += 1
        if query and query.casefold() not in page.title.casefold():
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
        })

    response = render(request, "mission/admin/editorial_workspace.html", {
        "pages": pages,
        "site_hostname": site.hostname,
        "query": query,
        "available_page_count": available_count,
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
