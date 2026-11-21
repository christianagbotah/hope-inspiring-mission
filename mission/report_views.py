"""Private, print-friendly monthly performance report for mission leadership."""
from django.contrib.auth.decorators import user_passes_test
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from .management_reporting import parse_month, management_report


@require_GET
@user_passes_test(
    lambda user: user.is_authenticated and user.is_active and user.is_superuser,
    login_url="/admin/login/",
)
def monthly_management_report(request):
    try:
        month = parse_month(request.GET.get("month"))
    except ValueError:
        return HttpResponse(
            "Invalid or future month. Select a month using YYYY-MM.",
            status=400,
            content_type="text/plain; charset=utf-8",
        )
    context = management_report(month)
    response = render(
        request, "mission/admin/monthly_management_report.html", context
    )
    response["Cache-Control"] = "no-store, private"
    response["X-Robots-Tag"] = "noindex, nofollow"
    response["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; script-src 'self'; base-uri 'none'; "
        "form-action 'self'; frame-ancestors 'none'"
    )
    return response
