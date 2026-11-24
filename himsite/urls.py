from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from django.views.static import serve as static_serve
from wagtail.admin import urls as wagtailadmin_urls
from wagtail import urls as wagtail_urls
from wagtail.documents import urls as wagtaildocs_urls
from wagtail.contrib.sitemaps.views import sitemap
from mission import views as mission_views
from mission.sponsor_views import sponsor_campaign_brief
from search import views as search_views

urlpatterns = [
    path("healthz/", mission_views.healthcheck, name="healthcheck"),
    path("robots.txt", mission_views.robots, name="robots"),
    path("sitemap.xml", sitemap, name="sitemap"),
    path("sponsor/campaign/<int:campaign_id>/", sponsor_campaign_brief, name="sponsor_campaign_brief"),
    path("support/<str:channel>/", mission_views.outgoing_support, name="outgoing_support"),
    path("support/campaign/<int:campaign_id>/", mission_views.outgoing_support, {"channel": "campaign"}, name="outgoing_campaign_support"),
    path("api/contact/", mission_views.submit_enquiry, name="submit_enquiry"),
    path("api/newsletter/", mission_views.subscribe_newsletter, name="subscribe_newsletter"),
    path("api/newsletter/confirm/<str:token>/", mission_views.confirm_newsletter, name="confirm_newsletter"),
    path("api/newsletter/unsubscribe/<str:token>/", mission_views.unsubscribe_newsletter, name="unsubscribe_newsletter"),

    path("admin/", include(wagtailadmin_urls)),
    path("documents/", include(wagtaildocs_urls)),
    path("search/", search_views.search, name="search"),
]
# Wagtail 2FA cannot verify the separate Django admin's session.
# While the MFA pilot is enabled, close that alternate password-only entry
# rather than leaving an administrator access path outside the OTP flow.
if not getattr(settings, "HIM_ADMIN_MFA_ENABLED", False):
    urlpatterns += [path("django-admin/", admin.site.urls)]
if settings.HIM_SERVE_MEDIA:
    urlpatterns += [
        path("media/<path:path>", static_serve, {"document_root": settings.MEDIA_ROOT}),
    ]
urlpatterns += [path("", include(wagtail_urls))]
