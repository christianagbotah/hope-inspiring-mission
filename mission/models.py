"""Hope Inspiring Mission's Wagtail editorial data model.

Public content is maintained in tree-structured Wagtail pages. The original
WordPress media and pages are imported in a repeat-safe management command.
Contact enquiries are intentionally separate private database records.
"""
from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.utils import timezone
from wagtail.admin.panels import FieldPanel, InlinePanel, MultiFieldPanel
from wagtail.blocks import CharBlock, RichTextBlock, BlockQuoteBlock, StructBlock, TextBlock, ListBlock, PageChooserBlock
from wagtail.contrib.settings.models import BaseSiteSetting, register_setting
from wagtail.fields import StreamField
from wagtail.images.blocks import ImageBlock
from wagtail.models import Page, Orderable, Site
from wagtail.search import index
from wagtail.snippets.models import register_snippet
from modelcluster.fields import ParentalKey


CONTENT_BLOCKS = [
    ("heading", CharBlock(label="Section heading", icon="title")),
    ("paragraph", RichTextBlock(label="Rich text", icon="doc-full")),
    ("quote", BlockQuoteBlock(label="Quotation")),
    ("image", ImageBlock(label="Photograph")),
    ("call_to_action", StructBlock([
        ("label", CharBlock(required=True)),
        ("url", CharBlock(required=True, help_text="Link to a page or secure external website")),
        ("description", TextBlock(required=False)),
    ], label="Call to action")),
]


class ContentPage(Page):
    """Abstract fields shared by editorial pages."""
    summary = models.TextField(blank=True, help_text="Short introduction shown on cards and beneath the page heading.")
    cover_image = models.ForeignKey(
        "wagtailimages.Image", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="+", help_text="The public cover photo."
    )
    body = StreamField(CONTENT_BLOCKS, blank=True, use_json_field=True)

    content_panels = Page.content_panels + [
        FieldPanel("summary"),
        FieldPanel("cover_image"),
        FieldPanel("body"),
    ]
    search_fields = Page.search_fields + [
        index.SearchField("summary"),
        index.SearchField("body"),
    ]

    class Meta:
        abstract = True


class StandardPage(ContentPage):
    template = "mission/standard_page.html"
    parent_page_types = ["home.HomePage", "mission.SectionIndexPage"]
    subpage_types = []


SECTION_CHOICES = [
    ("programs", "Projects & Programmes"),
    ("campaigns", "Donation Campaigns"),
    ("team", "Our Team"),
    ("news", "News & Updates"),
    ("events", "Events"),
    ("gallery", "Photo Galleries"),
    ("stories", "Impact Stories"),
]


class SectionIndexPage(Page):
    template = "mission/section_index_page.html"
    intro = models.TextField(blank=True)
    section_kind = models.CharField(max_length=32, choices=SECTION_CHOICES, default="programs")

    parent_page_types = ["home.HomePage"]
    subpage_types = [
        "mission.ProgramPage", "mission.CampaignPage", "mission.TeamMemberPage",
        "mission.ArticlePage", "mission.EventPage", "mission.AlbumPage",
        "mission.ImpactStoryPage", "mission.StandardPage"
    ]
    content_panels = Page.content_panels + [FieldPanel("intro"), FieldPanel("section_kind")]

    def get_context(self, request, *args, **kwargs):
        from django.core.paginator import Paginator

        context = super().get_context(request, *args, **kwargs)
        # A published page may still be password- or login-restricted.
        # The public index must never advertise those pages or draft titles.
        children = self.get_children().live().public()
        if self.section_kind == "events":
            today = timezone.localdate()
            scheduled, earlier, undated = [], [], []
            for child in children.specific():
                start = getattr(child, "start_date", None)
                if start is None:
                    undated.append(child)
                elif timezone.localtime(start).date() >= today:
                    scheduled.append(child)
                else:
                    earlier.append(child)
            scheduled.sort(key=lambda item: (item.start_date, item.path))
            earlier.sort(key=lambda item: (item.start_date, item.path), reverse=True)
            undated.sort(key=lambda item: item.path)
            ordered = scheduled + earlier + undated
        elif self.section_kind == "news":
            ordered = list(children.specific())
            ordered.sort(
                key=lambda item: (
                    getattr(item, "published_date", None) or timezone.datetime.min.date(),
                    item.path,
                ),
                reverse=True,
            )
        else:
            # Ordinary sections paginate the database queryset without
            # loading all pages or images into memory first.
            ordered = children.order_by("path").specific()

        page_obj = Paginator(ordered, 12).get_page(request.GET.get("page"))
        context["cards"] = list(page_obj.object_list)
        context["page_obj"] = page_obj
        context["section_kind"] = self.section_kind
        if self.section_kind == "events":
            groups = [
                ("Scheduled events", "Events with a published date today or later.",
                 scheduled),
                ("Earlier events", "Previously dated events and programme history.",
                 earlier),
                ("Events without published dates",
                 "The mission has not published a date for these event records.",
                 undated),
            ]
            selected = {item.pk for item in context["cards"]}
            context["event_groups"] = [
                {"title": title, "description": description,
                 "cards": [item for item in items if item.pk in selected]}
                for title, description, items in groups
                if any(item.pk in selected for item in items)
            ]
        return context


class ProgramPage(ContentPage):
    template = "mission/content_page.html"
    location = models.CharField(max_length=200, blank=True)
    project_status = models.CharField(max_length=120, blank=True)
    impact_note = models.TextField(blank=True)
    is_featured = models.BooleanField(default=True)
    parent_page_types = ["mission.SectionIndexPage"]
    subpage_types = []
    content_panels = ContentPage.content_panels + [
        MultiFieldPanel([
            FieldPanel("location"), FieldPanel("project_status"),
            FieldPanel("impact_note"), FieldPanel("is_featured"),
        ], heading="Programme details")
    ]


class CampaignPage(ContentPage):
    template = "mission/content_page.html"
    goal_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    verified_raised = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    currency_code = models.CharField(max_length=3, default="USD")
    verified_donation_url = models.URLField(blank=True)
    funding_use = models.TextField(
        blank=True,
        help_text="Describe specifically what each donation will support. Do not invent budgets or outcomes."
    )
    beneficiary_group = models.CharField(
        max_length=180, blank=True,
        help_text="Who will benefit? Do not disclose private beneficiary information."
    )
    fundraising_deadline = models.DateField(null=True, blank=True)
    funding_approved = models.BooleanField(
        default=False,
        help_text="Enable campaign-specific online giving only after verifying the goal, use of funds and provider destination."
    )
    parent_page_types = ["mission.SectionIndexPage"]
    subpage_types = []
    content_panels = ContentPage.content_panels + [
        MultiFieldPanel([
            FieldPanel("goal_amount"), FieldPanel("currency_code"),
            FieldPanel("funding_use"), FieldPanel("beneficiary_group"),
            FieldPanel("fundraising_deadline"), FieldPanel("verified_donation_url"),
            FieldPanel("funding_approved"),
        ], heading="Campaign readiness and verified fundraising")
    ]

    @property
    def readiness_missing(self):
        from .outbound import approved_support_url
        checks = [
            ("funding goal", self.goal_amount is not None and self.goal_amount > 0),
            ("public summary", len(self.summary.strip()) >= 50),
            ("cover photograph", bool(self.cover_image_id)),
            ("specific use of funds", len(self.funding_use.strip()) >= 40),
            ("verified payment destination", approved_support_url(self.verified_donation_url)),
        ]
        return [label for label, ready in checks if not ready]

    @property
    def ready_for_giving(self):
        return self.funding_approved and not self.readiness_missing

    def clean(self):
        super().clean()
        if self.goal_amount is not None and self.goal_amount <= 0:
            raise ValidationError({"goal_amount": "Funding goal must be greater than zero."})
        if self.funding_approved and self.readiness_missing:
            raise ValidationError({
                "funding_approved": "Cannot approve this campaign. Complete: "
                + ", ".join(self.readiness_missing)
            })

    @property
    def confirmed_total(self):
        from decimal import Decimal
        from django.db.models import Sum
        return self.reconciled_gifts.filter(
            status="verified", currency_code=self.currency_code
        ).aggregate(total=Sum("amount"))["total"] or Decimal("0")

    @property
    def confirmed_gift_count(self):
        return self.reconciled_gifts.filter(
            status="verified", currency_code=self.currency_code
        ).count()


class TeamMemberPage(ContentPage):
    template = "mission/content_page.html"
    role = models.CharField(max_length=200, blank=True)
    profile_link = models.URLField(blank=True)
    parent_page_types = ["mission.SectionIndexPage"]
    subpage_types = []
    content_panels = ContentPage.content_panels + [
        FieldPanel("role"), FieldPanel("profile_link")
    ]


class ArticlePage(ContentPage):
    template = "mission/content_page.html"
    published_date = models.DateField(default=timezone.localdate)
    parent_page_types = ["mission.SectionIndexPage"]
    subpage_types = []
    content_panels = ContentPage.content_panels + [FieldPanel("published_date")]


class EventPage(ContentPage):
    template = "mission/content_page.html"
    start_date = models.DateTimeField(null=True, blank=True)
    venue = models.CharField(max_length=250, blank=True)
    registration_url = models.URLField(blank=True)
    parent_page_types = ["mission.SectionIndexPage"]
    subpage_types = []
    content_panels = ContentPage.content_panels + [
        FieldPanel("start_date"), FieldPanel("venue"), FieldPanel("registration_url")
    ]


class ImpactStoryPage(ContentPage):
    template = "mission/content_page.html"
    location = models.CharField(max_length=180, blank=True)
    parent_page_types = ["mission.SectionIndexPage"]
    subpage_types = []
    content_panels = ContentPage.content_panels + [FieldPanel("location")]


class AlbumPage(ContentPage):
    template = "mission/album_page.html"
    parent_page_types = ["mission.SectionIndexPage"]
    subpage_types = []
    content_panels = ContentPage.content_panels + [
        InlinePanel("photos", label="Album photographs"),
    ]


class AlbumPhoto(Orderable):
    page = ParentalKey("mission.AlbumPage", on_delete=models.CASCADE, related_name="photos")
    image = models.ForeignKey("wagtailimages.Image", on_delete=models.CASCADE, related_name="+")
    caption = models.CharField(max_length=300, blank=True)
    panels = [FieldPanel("image"), FieldPanel("caption")]


class ContactPage(ContentPage):
    template = "mission/contact_page.html"
    parent_page_types = ["home.HomePage"]
    subpage_types = []

    def get_context(self, request, *args, **kwargs):
        """Prefill a *question*, never promise or record an event registration.

        An event reference is accepted only for a published page underneath
        the current Wagtail site. Invalid and foreign IDs reveal nothing.
        """
        context = super().get_context(request, *args, **kwargs)
        raw_id = request.GET.get("event", "")
        if not (raw_id.isascii() and raw_id.isdecimal() and 0 < len(raw_id) <= 16):
            return context
        site = Site.find_for_request(request)
        if site is None:
            return context
        event = EventPage.objects.live().public().filter(
            pk=int(raw_id), path__startswith=site.root_page.path
        ).first()
        if event is None:
            return context
        from django.utils.text import slugify
        context["selected_event"] = event
        context["event_enquiry_subject"] = ("Question about event: " + event.title)[:180]
        context["event_enquiry_tag"] = ("event-" + (slugify(event.slug) or str(event.pk)))[:80]
        context["event_public_url"] = event.get_url(request=request)
        return context


class VolunteerPage(ContentPage):
    template = "mission/volunteer_page.html"
    parent_page_types = ["home.HomePage"]
    subpage_types = []


class DonationPage(ContentPage):
    template = "mission/donation_page.html"
    parent_page_types = ["home.HomePage"]
    subpage_types = []


class PartnershipPage(ContentPage):
    """Dedicated sponsor and corporate partnership enquiry page."""
    template = "mission/partnership_page.html"
    parent_page_types = ["home.HomePage"]
    subpage_types = []

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        site = Site.find_for_request(request)
        campaigns = list(
            CampaignPage.objects.live().public()
            .filter(path__startswith=site.root_page.path)
            .order_by("title")
        ) if site else []
        requested = request.GET.get("project", "")
        selected_id = (
            int(requested) if len(requested) <= 16
            and requested.isdecimal() else None
        )
        context["sponsorable_campaigns"] = campaigns
        selected = next((c for c in campaigns if c.pk == selected_id), None)
        context["selected_campaign_id"] = selected.pk if selected else None
        context["selected_campaign"] = selected
        return context


class ImpactReportPage(Page):
    """Impact claims must be documented and separately approved before display."""
    template = "mission/impact_report_page.html"
    intro = models.TextField(
        blank=True,
        help_text="A short description of the mission's approach to evidence and transparency."
    )
    parent_page_types = ["home.HomePage"]
    subpage_types = []
    content_panels = Page.content_panels + [FieldPanel("intro")]

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        context["approved_results"] = ImpactResult.objects.filter(
            status="approved"
        ).select_related("programme").order_by("-outcome_date", "-pk")[:40]
        # An approved impact report may have a related programme that later
        # becomes private. Keep the approved report, but never link to the
        # restricted programme or disclose its unpublished page title.
        context["public_programme_ids"] = set(
            ProgramPage.objects.live().public()
            .filter(path__startswith=self.get_parent().path)
            .values_list("pk", flat=True)
        )
        context["impact_stories"] = ImpactStoryPage.objects.live().public().filter(
            path__startswith=self.get_parent().path
        ).order_by("path")[:6]
        return context


@register_setting
class SiteIdentity(BaseSiteSetting):
    """Editable nonprofit details. Do not store bank credentials here."""
    site_logo = models.ForeignKey(
        "wagtailimages.Image", on_delete=models.SET_NULL, blank=True, null=True,
        related_name="+", help_text="Header logo; a clear tree mark works best"
    )
    site_favicon = models.ForeignKey(
        "wagtailimages.Image", on_delete=models.SET_NULL, blank=True, null=True,
        related_name="+", help_text="Square browser tab and mobile icon"
    )
    email = models.EmailField(default="hopeinspiringmission@gmail.com")
    phone_us = models.CharField(max_length=50, default="+1 (760) 457-7287")
    phone_gh = models.CharField(max_length=50, default="+233 (059) 500-1335")
    phone_gh_alt = models.CharField(max_length=50, blank=True, default="+233 (024) 858-0962")
    us_address = models.TextField(default="4401 Little Rd Suite 550-194, Arlington, TX 76016, USA")
    gh_address = models.TextField(default="Post Office Box AD2337, Adenta, Accra, Ghana")
    mission = models.TextField(blank=True)
    vision = models.TextField(blank=True)
    philosophy = models.TextField(blank=True)
    footer_text = models.TextField(blank=True)
    facebook_url = models.URLField(blank=True)
    instagram_url = models.URLField(blank=True)
    youtube_url = models.URLField(blank=True)
    search_console_token = models.CharField(
        max_length=130, blank=True,
        validators=[RegexValidator(r"^[a-zA-Z0-9_-]{8,130}$",
            message="Enter only the Google Search Console verification token, not the full HTML tag.")],
        help_text="Paste only the content value from Google's HTML verification meta tag. Leave empty until a verified owner supplies it."
    )
    analytics_measurement_id = models.CharField(
        max_length=20, blank=True,
        validators=[RegexValidator(r"^G-[A-Z0-9]{7,15}$",
            message="Enter an approved Google Analytics 4 measurement ID, such as G-ABC123DEF0.")],
        help_text="Optional GA4 measurement ID. Analytics remains off until a visitor explicitly consents."
    )
    paypal_url = models.URLField(default="https://www.paypal.com/paypalme/himfi", blank=True)
    cashapp_url = models.URLField(default="https://cash.app/$HIMFI", blank=True)
    zelle_email = models.EmailField(default="hopeinspiringmission@gmail.com", blank=True)
    paypal_approved = models.BooleanField(
        default=False,
        help_text="Only enable after the mission's authorised treasurer has verified ownership, settlement and the exact PayPal receiving address."
    )
    cashapp_approved = models.BooleanField(
        default=False,
        help_text="Only enable after the mission's authorised treasurer has verified ownership, settlement and the exact Cash App receiving address."
    )
    zelle_approved = models.BooleanField(
        default=False,
        help_text="Only display this Zelle address after the mission has verified the recipient identity and approved donation instructions."
    )

    def clean(self):
        super().clean()
        from .outbound import approved_support_url
        problems = {}
        for flag, field in (
            ("paypal_approved", "paypal_url"),
            ("cashapp_approved", "cashapp_url"),
        ):
            if getattr(self, flag) and not approved_support_url(getattr(self, field)):
                problems[flag] = "Approval requires a valid, provider-allowlisted HTTPS giving URL."
        if self.zelle_approved and not self.zelle_email:
            problems["zelle_approved"] = "Approval requires a verified receiving email address."
        if self.pk:
            previous = type(self).objects.filter(pk=self.pk).values(
                "paypal_url", "cashapp_url", "zelle_email"
            ).first()
            if previous:
                for flag, field in (
                    ("paypal_approved", "paypal_url"),
                    ("cashapp_approved", "cashapp_url"),
                    ("zelle_approved", "zelle_email"),
                ):
                    if getattr(self, flag) and previous[field] != getattr(self, field):
                        problems[flag] = (
                            "Turn off approval before changing the receiving destination. "
                            "Verify ownership of the new destination and reapprove separately."
                        )
        if problems:
            raise ValidationError(problems)

    panels = [
        MultiFieldPanel([
            FieldPanel("site_logo"), FieldPanel("site_favicon")
        ], heading="Logo and favicon"),
        MultiFieldPanel([
            FieldPanel("email"), FieldPanel("phone_us"), FieldPanel("phone_gh"),
            FieldPanel("phone_gh_alt"), FieldPanel("us_address"), FieldPanel("gh_address"),
        ], heading="Contact and addresses"),
        MultiFieldPanel([
            FieldPanel("mission"), FieldPanel("vision"), FieldPanel("philosophy"),
            FieldPanel("footer_text"),
        ], heading="Mission and messaging"),
        MultiFieldPanel([
            FieldPanel("facebook_url"), FieldPanel("instagram_url"), FieldPanel("youtube_url"),
        ], heading="Social profiles"),
        MultiFieldPanel([
            FieldPanel("search_console_token"), FieldPanel("analytics_measurement_id"),
        ], heading="Website discovery and consent-based analytics"),
        MultiFieldPanel([
            FieldPanel("paypal_url"), FieldPanel("paypal_approved"),
            FieldPanel("cashapp_url"), FieldPanel("cashapp_approved"),
            FieldPanel("zelle_email"), FieldPanel("zelle_approved"),
        ], heading="External donation channels — ownership approval required"),
    ]


@register_setting
class PublicNavigationSettings(BaseSiteSetting):
    """Owner-editable header menu, without changing the public page tree.

    An empty menu is treated as the reviewed four-group default. When a
    custom menu exists, only published, unrestricted direct children of this
    Wagtail site's home can be shown; the runtime checks every selected page.
    """
    menu_groups = StreamField(
        [
            ("group", StructBlock(
                [
                    ("label", CharBlock(
                        max_length=24, required=True,
                        help_text="Brief parent title, e.g. Our Work.",
                    )),
                    ("pages", ListBlock(
                        PageChooserBlock(required=True),
                        min_num=1, max_num=7,
                        help_text="Choose up to seven published public pages.",
                    )),
                ],
                label="Dropdown group", icon="list-ul",
            )),
        ],
        blank=True, default=list, use_json_field=True,
        help_text=(
            "Optional custom header menu. Add up to four dropdown groups, "
            "choose pages using Wagtail's graphical page chooser, and drag "
            "to reorder. Keep this empty to use the safe default. Home, "
            "Contact, Search and Donate remain direct links. Only published, "
            "unrestricted pages directly under this site's home appear."
        ),
    )

    panels = [FieldPanel("menu_groups")]

    class Meta:
        verbose_name = "Public navigation"
        verbose_name_plural = "Public navigation"

    def clean(self):
        super().clean()
        if len(self.menu_groups) > 4:
            raise ValidationError({
                "menu_groups": (
                    "Use at most four dropdown groups to keep the header readable."
                ),
            })


@register_snippet
class Partner(models.Model):
    name = models.CharField(max_length=180)
    website = models.URLField(blank=True)
    logo = models.ForeignKey("wagtailimages.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    sort_order = models.PositiveSmallIntegerField(default=100)
    panels = [FieldPanel("name"), FieldPanel("website"), FieldPanel("logo"), FieldPanel("sort_order")]

    def __str__(self):
        return self.name

    class Meta:
        ordering = ["sort_order", "name"]


@register_snippet
class Testimonial(models.Model):
    name = models.CharField(max_length=180)
    attribution = models.CharField(max_length=160, blank=True)
    quote = models.TextField()
    approved = models.BooleanField(default=False)
    panels = [FieldPanel("name"), FieldPanel("attribution"), FieldPanel("quote"), FieldPanel("approved")]

    def __str__(self):
        return self.name


@register_snippet
class Enquiry(models.Model):
    KIND_CHOICES = [
        ("contact", "Contact"), ("volunteer", "Volunteer"),
        ("partnership", "Partnership / Sponsorship")
    ]
    STAGE_CHOICES = [
        ("new", "New"), ("contacted", "Contacted"),
        ("qualified", "Qualified"), ("follow_up", "Follow-up due"),
        ("won", "Partnership established"), ("closed", "Closed")
    ]
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default="contact")
    name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=40, blank=True)
    subject = models.CharField(max_length=180, blank=True)
    organization = models.CharField(max_length=180, blank=True)
    interested_campaign = models.ForeignKey(
        "mission.CampaignPage", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="sponsorship_enquiries",
        help_text="Published mission campaign the prospective partner selected. A general enquiry may leave this blank."
    )
    stage = models.CharField(max_length=24, choices=STAGE_CHOICES, default="new", db_index=True)
    SOURCE_CHOICES = [
        ("unattributed", "Unattributed"),
        ("whatsapp", "WhatsApp outreach link"),
        ("facebook", "Facebook outreach link"),
        ("linkedin", "LinkedIn outreach link"),
        ("email", "Email outreach link"),
        ("qr", "QR / printed outreach link"),
        ("other", "Other tagged outreach"),
    ]
    referral_source = models.CharField(
        max_length=18, choices=SOURCE_CHOICES,
        default="unattributed", db_index=True,
        help_text="Unverified referral tag supplied with the visitor's form; it is not proof of the actual traffic source."
    )
    outreach_campaign = models.SlugField(
        max_length=80, blank=True,
        help_text="Optional outreach tag, supplied in the enquiry link and not independently verified."
    )
    staff_notes = models.TextField(blank=True, help_text="Internal only; never shown publicly.")
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="hope_assigned_enquiries",
        help_text="Staff member responsible for following up."
    )
    follow_up_on = models.DateField(
        null=True, blank=True, db_index=True,
        help_text="Next date to contact the person; not an automatic message."
    )
    contacted_at = models.DateTimeField(
        null=True, blank=True,
        help_text="Record the actual time of the last interaction, if known."
    )
    message = models.TextField()
    # Only the configured SMTP submission result is observed here, never
    # recipient inbox delivery. Existing historical entries remain unknown.
    MAIL_HANDOFF_CHOICES = [
        ("unknown", "Historical: not observed"),
        ("disabled", "No attempt: notifications disabled"),
        ("attempting", "Submission started: outcome unconfirmed"),
        ("accepted", "Accepted by configured mail server (inbox unverified)"),
        ("failed", "Mail-server submission failed"),
    ]
    mail_handoff_status = models.CharField(
        max_length=16, choices=MAIL_HANDOFF_CHOICES,
        default="unknown", db_index=True, editable=False,
    )
    mail_handoff_at = models.DateTimeField(
        null=True, blank=True, editable=False,
        help_text="Most recent submission attempt; not delivery or read time.",
    )
    consent_at = models.DateTimeField(default=timezone.now)
    received_at = models.DateTimeField(auto_now_add=True)
    read = models.BooleanField(default=False)
    panels = [FieldPanel("kind"), FieldPanel("name"), FieldPanel("email"),
              FieldPanel("phone"), FieldPanel("subject"), FieldPanel("organization"),
              FieldPanel("interested_campaign"), FieldPanel("stage"), FieldPanel("referral_source"),
              FieldPanel("outreach_campaign"), FieldPanel("assigned_to"),
              FieldPanel("follow_up_on"), FieldPanel("contacted_at"),
              FieldPanel("staff_notes"), FieldPanel("message"), FieldPanel("read")]

    class Meta:
        ordering = ["-received_at"]
        permissions = [
            ("handle_assigned_enquiries", "Can handle only assigned Hope Mission enquiries"),
        ]

    def __str__(self):
        return f"{self.kind}: {self.name} ({self.received_at:%Y-%m-%d})"


class EnquiryStaffAction(models.Model):
    """Private event audit for staff-driven follow-up actions.

    This table excludes message text, visitor addresses and sensitive notes.
    It does not imply the visitor received any email.
    """
    ACTION_CHOICES = [
        ("claim", "Assigned to staff member"),
        ("delegate", "Delegated to approved staff member"),
        ("schedule", "Follow-up date changed"),
        ("contacted", "Staff confirmed actual contact"),
    ]
    enquiry = models.ForeignKey(
        "mission.Enquiry", on_delete=models.CASCADE, related_name="staff_actions"
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
        related_name="hope_enquiry_actions",
    )
    action = models.CharField(max_length=16, choices=ACTION_CHOICES)
    delegated_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="hope_received_delegations",
        help_text="Staff assignee selected for an audited delegation; no visitor details.",
    )
    previous_follow_up_on = models.DateField(null=True, blank=True)
    new_follow_up_on = models.DateField(null=True, blank=True)
    occurred_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-occurred_at", "-pk"]

    def __str__(self):
        return f"Enquiry #{self.enquiry_id} — {self.get_action_display()}"


@register_snippet
class NewsletterSubscriber(models.Model):
    email = models.EmailField(unique=True)
    subscribed_at = models.DateTimeField(auto_now_add=True)
    active = models.BooleanField(default=True)
    panels = [FieldPanel("email"), FieldPanel("active")]

    def __str__(self):
        return self.email



class SubmissionAttempt(models.Model):
    """Short-lived rate-limit audit with a one-way keyed request token, no raw IP."""
    key = models.CharField(max_length=64, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["key", "created_at"])]



class SupportClick(models.Model):
    """Anonymous outbound-intent telemetry. NOT donations or revenue."""
    CHANNEL_CHOICES = [("paypal", "PayPal"), ("cashapp", "Cash App"), ("campaign", "Campaign")]
    channel = models.CharField(max_length=18, choices=CHANNEL_CHOICES)
    campaign = models.ForeignKey(
        "mission.CampaignPage", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="outbound_clicks"
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        indexes = [models.Index(fields=["channel", "created_at"])]
        ordering = ["-created_at"]


@register_snippet
class VerifiedGift(models.Model):
    """Manually reconciled gifts; no card details, donor PII or payment credentials.

    Records remain excluded from fundraising totals until a staff member enters
    an externally verified reference and marks the record verified.
    """
    STATUS_CHOICES = [
        ("pending", "Pending reconciliation"),
        ("verified", "Verified with payment provider"),
        ("reversed", "Refunded / reversed"),
    ]
    campaign = models.ForeignKey(
        "mission.CampaignPage", null=True, blank=True,
        on_delete=models.PROTECT, related_name="reconciled_gifts"
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency_code = models.CharField(max_length=3, choices=[("USD","USD"),("GHS","₵")], default="USD")
    provider = models.CharField(max_length=90)
    external_reference = models.CharField(
        max_length=150, unique=True,
        help_text="Provider receipt/transaction reference, not a card number"
    )
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default="pending", db_index=True)
    received_on = models.DateField(default=timezone.localdate)
    reconciled_at = models.DateTimeField(null=True, blank=True, editable=False)
    internal_note = models.TextField(blank=True, help_text="No payment card or donor secrets")
    panels = [
        FieldPanel("campaign"),FieldPanel("amount"),FieldPanel("currency_code"),
        FieldPanel("provider"),FieldPanel("external_reference"),FieldPanel("received_on"),
        FieldPanel("status"),FieldPanel("internal_note")
    ]

    def clean(self):
        from django.core.exceptions import ValidationError
        super().clean()
        if self.amount is not None and self.amount <= 0:
            raise ValidationError({"amount": "Gift amount must be greater than zero."})
        if self.status == "verified" and not (self.external_reference or "").strip():
            raise ValidationError({"external_reference": "Verified gifts need a provider reference."})
        if self.campaign_id and self.currency_code != self.campaign.currency_code:
            raise ValidationError({"currency_code": "Currency must match the campaign currency."})

    def save(self, *args, **kwargs):
        if self.status == "verified" and not self.reconciled_at:
            self.reconciled_at = timezone.now()
        elif self.status != "verified":
            self.reconciled_at = None
        return super().save(*args, **kwargs)

    class Meta:
        ordering = ["-received_on", "-id"]
        indexes = [models.Index(fields=["status", "currency_code", "received_on"])]

    def __str__(self):
        return f"{self.get_status_display()}: {self.currency_code} {self.amount} ({self.provider})"

@register_snippet
class ImpactResult(models.Model):
    """One independently documented programme activity, not a unique-person total.

    Staff may record draft outcomes, but only mission-reviewed entries can
    appear on the public website. Private evidence notes stay private.
    """
    STATUS_CHOICES = [
        ("draft", "Draft / awaiting evidence"),
        ("approved", "Reviewed and approved for publication"),
        ("withdrawn", "Withdrawn / corrected"),
    ]
    UNIT_CHOICES = [
        ("people", "People participated (may overlap across activities)"),
        ("sessions", "Programme sessions"),
        ("items", "Materials / items distributed"),
        ("hours", "Volunteer service hours"),
        ("events", "Events / outreach activities"),
    ]
    SOURCE_CHOICES = [
        ("register", "Attendance or participation register"),
        ("distribution", "Signed distribution record"),
        ("programme", "Programme delivery report"),
        ("partner", "Partner confirmation"),
        ("other", "Other internal supporting evidence"),
    ]
    programme = models.ForeignKey(
        "mission.ProgramPage", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="documented_results",
        help_text="Optional linked programme page. If the page is removed, the record remains."
    )
    label = models.CharField(
        max_length=125,
        help_text="Example: Digital literacy training session attendance."
    )
    quantity = models.PositiveIntegerField(
        help_text="Count supported by the evidence, not an estimate."
    )
    unit = models.CharField(max_length=15, choices=UNIT_CHOICES)
    outcome_date = models.DateField(default=timezone.localdate)
    public_summary = models.TextField(
        help_text="Describe what happened, without identifying private beneficiaries."
    )
    evidence_type = models.CharField(max_length=16, choices=SOURCE_CHOICES, blank=True)
    evidence_reference = models.CharField(
        max_length=120, blank=True, null=True, unique=True,
        help_text="Unique internal proof reference (not a person's name or contact detail)."
    )
    evidence_note = models.TextField(
        blank=True,
        help_text="PRIVATE: where staff can independently confirm this record. Do not insert identities or card details."
    )
    reviewer_name = models.CharField(
        max_length=120, blank=True,
        help_text="The authorized mission officer who reviewed the evidence."
    )
    status = models.CharField(
        max_length=12, choices=STATUS_CHOICES, default="draft", db_index=True
    )
    approved_at = models.DateTimeField(null=True, blank=True, editable=False)
    panels = [
        FieldPanel("programme"),
        FieldPanel("label"), FieldPanel("quantity"),
        FieldPanel("unit"), FieldPanel("outcome_date"),
        FieldPanel("public_summary"),
        MultiFieldPanel([
            FieldPanel("evidence_type"), FieldPanel("evidence_reference"),
            FieldPanel("evidence_note"), FieldPanel("reviewer_name"),
            FieldPanel("status"),
        ], heading="Private evidence, approval and accountability"),
    ]

    class Meta:
        ordering = ["-outcome_date", "-pk"]
        indexes = [models.Index(fields=["status", "outcome_date"])]

    def clean(self):
        super().clean()
        if self.quantity is None or self.quantity < 1:
            raise ValidationError({"quantity": "The recorded quantity must be at least one."})
        if self.outcome_date and self.outcome_date > timezone.localdate():
            raise ValidationError({"outcome_date": "Do not publish an outcome from the future."})
        if self.status == "approved":
            missing = []
            if len((self.public_summary or "").strip()) < 40:
                missing.append("a meaningful public description (40 characters)")
            if not self.evidence_type:
                missing.append("an evidence source type")
            if len((self.evidence_reference or "").strip()) < 5:
                missing.append("a unique evidence reference")
            if len((self.evidence_note or "").strip()) < 25:
                missing.append("private evidence instructions (25 characters)")
            if len((self.reviewer_name or "").strip()) < 3:
                missing.append("an accountable mission reviewer")
            if missing:
                raise ValidationError({
                    "status": "Cannot publish without: " + ", ".join(missing) + "."
                })

    def save(self, *args, **kwargs):
        # Defensive gate when records are created by scripts or imports,
        # not only when submitted through a Wagtail form.
        if self.status == "approved":
            self.full_clean()
            if not self.approved_at:
                self.approved_at = timezone.now()
        else:
            self.approved_at = None
        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = set(kwargs["update_fields"]) | {"approved_at"}
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.outcome_date}: {self.label} ({self.quantity} {self.unit})"

class StaffDigestDelivery(models.Model):
    """De-duplication record for staff-only daily triage notification.

    Contains no names, addresses, visitor messages or donor details.
    """
    digest_date = models.DateField(unique=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["-digest_date"]

    def __str__(self):
        return f"Internal lead summary {self.digest_date}"

@register_snippet
class WebsiteExpense(models.Model):
    """Staff-reconciled website operating expenditure; never inferred from traffic."""
    CATEGORY_CHOICES = [
        ("domain", "Domain renewal"),
        ("hosting", "Hosting / server"),
        ("development", "Development and maintenance"),
        ("outreach", "Approved outreach / advertising"),
        ("other", "Other website operating cost"),
    ]
    STATUS_CHOICES = [
        ("draft", "Draft / awaiting supporting evidence"),
        ("verified", "Verified against an expense record"),
    ]
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    vendor = models.CharField(max_length=120, help_text="Provider or invoice issuer")
    incurred_on = models.DateField(default=timezone.localdate)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency_code = models.CharField(
        max_length=3, choices=[("USD", "USD"), ("GHS", "₵")], default="USD"
    )
    reference = models.CharField(
        max_length=125, unique=True, null=True, blank=True,
        help_text="Unique invoice or receipt reference; never a card number or password"
    )
    evidence_note = models.TextField(
        blank=True,
        help_text="PRIVATE: where a staff member can verify the actual invoice or receipt"
    )
    status = models.CharField(
        max_length=12, choices=STATUS_CHOICES, default="draft", db_index=True
    )
    verified_at = models.DateTimeField(null=True, blank=True, editable=False)
    panels = [
        FieldPanel("category"), FieldPanel("vendor"),
        FieldPanel("incurred_on"), FieldPanel("amount"),
        FieldPanel("currency_code"), FieldPanel("reference"),
        FieldPanel("evidence_note"), FieldPanel("status"),
    ]

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError
        errors = {}
        if self.amount is None or self.amount <= 0:
            errors["amount"] = "Website expense must be greater than zero."
        if self.status == "verified":
            if not (self.reference or "").strip():
                errors["reference"] = "A verified cost must have a source reference."
            if len((self.evidence_note or "").strip()) < 15:
                errors["evidence_note"] = "Describe where the actual invoice can be verified."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.status == "verified":
            self.full_clean()
            if not self.verified_at:
                self.verified_at = timezone.now()
        else:
            self.verified_at = None
        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = set(kwargs["update_fields"]) | {"verified_at"}
        return super().save(*args, **kwargs)

    class Meta:
        ordering = ["-incurred_on", "-pk"]
        indexes = [models.Index(fields=["status", "currency_code", "incurred_on"])]

    def __str__(self):
        return f"{self.get_category_display()}: {self.currency_code} {self.amount}"
