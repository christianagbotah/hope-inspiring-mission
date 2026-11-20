"""Hope Inspiring Mission's Wagtail editorial data model.

Public content is maintained in tree-structured Wagtail pages. The original
WordPress media and pages are imported in a repeat-safe management command.
Contact enquiries are intentionally separate private database records.
"""
from django.db import models
from django.utils import timezone
from wagtail.admin.panels import FieldPanel, InlinePanel, MultiFieldPanel
from wagtail.blocks import CharBlock, RichTextBlock, BlockQuoteBlock, StructBlock, TextBlock
from wagtail.contrib.settings.models import BaseSiteSetting, register_setting
from wagtail.fields import StreamField
from wagtail.images.blocks import ImageBlock
from wagtail.models import Page, Orderable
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
        context = super().get_context(request, *args, **kwargs)
        children = list(self.get_children().live().specific())
        if self.section_kind == "events":
            children.sort(key=lambda p: (getattr(p, "start_date", None) or timezone.datetime(2020,1,1, tzinfo=timezone.get_current_timezone())),reverse=True)
        elif self.section_kind == "news":
            children.sort(key=lambda p: getattr(p, "published_date", None) or timezone.localdate(), reverse=True)
        else:
            children.sort(key=lambda p: p.path)
        context["cards"] = children
        context["section_kind"] = self.section_kind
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
    parent_page_types = ["mission.SectionIndexPage"]
    subpage_types = []
    content_panels = ContentPage.content_panels + [
        MultiFieldPanel([
            FieldPanel("goal_amount"), FieldPanel("verified_raised"),
            FieldPanel("currency_code"), FieldPanel("verified_donation_url"),
        ], heading="Verified fundraising data")
    ]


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


class VolunteerPage(ContentPage):
    template = "mission/volunteer_page.html"
    parent_page_types = ["home.HomePage"]
    subpage_types = []


class DonationPage(ContentPage):
    template = "mission/donation_page.html"
    parent_page_types = ["home.HomePage"]
    subpage_types = []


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
    paypal_url = models.URLField(default="https://www.paypal.com/paypalme/himfi", blank=True)
    cashapp_url = models.URLField(default="https://cash.app/$HIMFI", blank=True)
    zelle_email = models.EmailField(default="hopeinspiringmission@gmail.com", blank=True)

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
            FieldPanel("paypal_url"), FieldPanel("cashapp_url"), FieldPanel("zelle_email"),
        ], heading="External donation channels"),
    ]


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
    KIND_CHOICES = [("contact", "Contact"), ("volunteer", "Volunteer")]
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default="contact")
    name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=40, blank=True)
    subject = models.CharField(max_length=180, blank=True)
    message = models.TextField()
    consent_at = models.DateTimeField(default=timezone.now)
    received_at = models.DateTimeField(auto_now_add=True)
    read = models.BooleanField(default=False)
    panels = [FieldPanel("kind"), FieldPanel("name"), FieldPanel("email"),
              FieldPanel("phone"), FieldPanel("subject"), FieldPanel("message"),
              FieldPanel("read")]

    class Meta:
        ordering = ["-received_at"]

    def __str__(self):
        return f"{self.kind}: {self.name} ({self.received_at:%Y-%m-%d})"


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

