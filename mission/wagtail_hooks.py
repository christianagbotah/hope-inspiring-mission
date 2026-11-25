"""Add a secure Growth & Impact dashboard to the Wagtail sidebar."""
from django.urls import path, reverse
from wagtail import hooks
from wagtail.admin.menu import MenuItem
from .growth_views import growth_dashboard, download_growth_report
from .lead_actions import update_enquiry_followup
from .lead_triage import lead_triage
from .outreach_views import outreach_toolkit
from .report_views import monthly_management_report
from .editorial_workspace import editorial_workspace
from .staff_followups import can_handle_assigned_enquiries, my_followups, update_my_followup


class EditorialMenuItem(MenuItem):
    def is_shown(self, request):
        return bool(request.user.is_authenticated and request.user.is_active and request.user.is_staff)


class StaffFollowupsMenuItem(MenuItem):
    def is_shown(self, request):
        return can_handle_assigned_enquiries(request.user)


class GrowthMenuItem(MenuItem):
    def is_shown(self, request):
        return request.user.is_authenticated and request.user.is_active and request.user.is_superuser


@hooks.register("register_admin_urls")
def growth_admin_urls():
    return [
        path("editorial/", editorial_workspace, name="mission_editorial_workspace"),
        path("my-followups/", my_followups, name="mission_my_followups"),
        path("my-followups/<int:enquiry_id>/action/", update_my_followup,
             name="mission_my_followup_action"),
        path("lead-triage/", lead_triage, name="mission_lead_triage"),
        path("growth/", growth_dashboard, name="mission_growth_dashboard"),
        path("growth/export.csv", download_growth_report, name="mission_growth_export"),
        path("growth/report/", monthly_management_report, name="mission_monthly_management_report"),
        path("growth/enquiries/<int:enquiry_id>/action/", update_enquiry_followup,
             name="mission_enquiry_action"),
        path("outreach/", outreach_toolkit, name="mission_outreach_toolkit"),
    ]


@hooks.register("register_admin_menu_item")
def lead_triage_menu_item():
    return GrowthMenuItem(
        "Lead Triage", reverse("mission_lead_triage"),
        icon_name="user", order=372,
    )


@hooks.register("register_admin_menu_item")
def growth_menu_item():
    return GrowthMenuItem(
        "Growth & Impact",
        reverse("mission_growth_dashboard"),
        icon_name="chart", order=375
    )



@hooks.register("register_admin_menu_item")
def outreach_menu_item():
    return GrowthMenuItem(
        "Outreach Toolkit",
        reverse("mission_outreach_toolkit"),
        icon_name="link", order=376
    )


@hooks.register("register_admin_menu_item")
def editorial_workspace_menu_item():
    return EditorialMenuItem(
        "Editorial Workspace", reverse("mission_editorial_workspace"),
        icon_name="doc-full", order=374,
    )

@hooks.register("register_admin_menu_item")
def staff_followups_menu_item():
    return StaffFollowupsMenuItem(
        "My Follow-ups", reverse("mission_my_followups"),
        icon_name="user", order=373,
    )

