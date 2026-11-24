from django.conf import settings


class PublicSecurityHeaders:
    """Defence-in-depth for the public staging website, not Wagtail admin."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if settings.HIM_STAGING:
            response["X-Robots-Tag"] = "noindex, nofollow, noarchive"
        if request.path.startswith(("/admin/", "/django-admin/")):
            response["Cache-Control"] = "private, no-store"
            # Keep Wagtail's own scripts/styles functional while forbidding
            # plugin content and framing of the administrator interface.
            response["Content-Security-Policy"] = "object-src 'none'; frame-ancestors 'none'; script-src 'self' 'unsafe-inline'"
        else:
            response["Referrer-Policy"] = "strict-origin-when-cross-origin"
            response["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
            response["Content-Security-Policy"] = (
                "default-src 'self'; object-src 'none'; frame-ancestors 'none'; "
                "base-uri 'self'; form-action 'self'; "
                "img-src 'self' data: https:; style-src 'self' 'unsafe-inline'; "
                "script-src 'self' https://www.googletagmanager.com; "
                "font-src 'self' data:; "
                "connect-src 'self' https://www.google-analytics.com https://region1.google-analytics.com"
            )
        # Signed newsletter URLs and user-entered search terms may be private.
        # Refuse to forward them as Referer, even to same-origin links or scripts.
        # Analytics on both types of pages is separately disabled in the views.
        if request.path == "/search/" or request.path.startswith((
            "/api/newsletter/confirm/", "/api/newsletter/unsubscribe/"
        )):
            response["Referrer-Policy"] = "no-referrer"
        return response
