from django.db import models
from wagtail.admin.panels import FieldPanel, InlinePanel, MultiFieldPanel
from wagtail.models import Page, Orderable
from modelcluster.fields import ParentalKey


class HomePage(Page):
    """Editable homepage and a multi-slide hero managed by Wagtail editors."""
    hero_intro = models.TextField(blank=True)
    about_heading = models.CharField(max_length=220, default="Real change begins when someone believes in you.")
    about_text = models.TextField(blank=True)
    about_image = models.ForeignKey("wagtailimages.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    mission_heading = models.CharField(max_length=200, default="Built on purpose. Driven by people.")
    impact_one_number = models.CharField(max_length=30, default="100+")
    impact_one_label = models.CharField(max_length=160, default="Men reached through discipleship (historical)")
    impact_two_number = models.CharField(max_length=30, default="200+")
    impact_two_label = models.CharField(max_length=160, default="Pupils supported (historical)")
    impact_three_number = models.CharField(max_length=30, default="5")
    impact_three_label = models.CharField(max_length=160, default="Computers donated (historical)")
    volunteer_heading = models.CharField(max_length=220, default="Your compassion can change someone's story.")
    volunteer_intro = models.TextField(blank=True)
    volunteer_image = models.ForeignKey("wagtailimages.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    slide_interval = models.PositiveSmallIntegerField(default=6, help_text="Seconds between slides; recommended 5–8.")
    autoplay_slider = models.BooleanField(default=True)

    parent_page_types = ["wagtailcore.Page"]
    subpage_types = [
        "mission.SectionIndexPage", "mission.StandardPage", "mission.ContactPage",
        "mission.VolunteerPage", "mission.DonationPage",
        "mission.PartnershipPage", "mission.ImpactReportPage"
    ]
    content_panels = Page.content_panels + [
        MultiFieldPanel([
            FieldPanel("autoplay_slider"), FieldPanel("slide_interval"),
            InlinePanel("hero_slides", label="Homepage hero slide"),
        ], heading="Homepage hero slider"),
        MultiFieldPanel([
            FieldPanel("about_heading"), FieldPanel("about_text"), FieldPanel("about_image"),
        ], heading="About the mission"),
        MultiFieldPanel([
            FieldPanel("impact_one_number"), FieldPanel("impact_one_label"),
            FieldPanel("impact_two_number"), FieldPanel("impact_two_label"),
            FieldPanel("impact_three_number"), FieldPanel("impact_three_label"),
        ], heading="Verified historic programme statistics"),
        MultiFieldPanel([
            FieldPanel("mission_heading"), FieldPanel("volunteer_heading"),
            FieldPanel("volunteer_intro"), FieldPanel("volunteer_image"),
        ], heading="Additional homepage content"),
    ]

    def get_context(self, request, *args, **kwargs):
        from django.utils import timezone
        from mission.models import (
            Partner, Testimonial, ProgramPage, CampaignPage, ArticlePage,
            TeamMemberPage, EventPage, SectionIndexPage,
        )
        context=super().get_context(request,*args,**kwargs)
        # Preload the hero and its images once. The template reuses this list
        # for preloads, slides, controls and fallback imagery, without stale
        # response caching or weakening live public-page restrictions.
        slides=list(self.hero_slides.select_related("image").all())
        context["hero_slides"]=slides
        context["first_hero_slide"]=slides[0] if slides else None
        context["last_hero_slide"]=slides[-1] if slides else None
        # Only surface published and unrestricted content beneath this homepage.
        # A page can be live but password-/login-restricted; never advertise it
        # through a public teaser even when the section listing hides it.
        context["projects"]=ProgramPage.objects.live().public().filter(path__startswith=self.path,is_featured=True).select_related("cover_image", "content_type").order_by("path")[:3]
        context["campaigns"]=CampaignPage.objects.live().public().filter(path__startswith=self.path).select_related("cover_image", "content_type").order_by("path")[:3]
        context["team"]=TeamMemberPage.objects.live().public().filter(path__startswith=self.path).select_related("cover_image", "content_type").order_by("path")[:3]
        context["news"]=ArticlePage.objects.live().public().filter(path__startswith=self.path).select_related("cover_image", "content_type").order_by("-published_date")[:3]
        # Promote only published and unrestricted future events within this
        # website. Empty schedules never invent an event or imply attendance.
        context["events_index"] = SectionIndexPage.objects.live().public().filter(
            path__startswith=self.path, section_kind="events",
        ).order_by("path").first()
        context["upcoming_events"] = EventPage.objects.live().public().filter(
            path__startswith=self.path, start_date__gte=timezone.now(),
        ).select_related("cover_image", "content_type").order_by("start_date", "path")[:3]
        context["partners"]=Partner.objects.select_related("logo")[:12]
        context["testimonials"]=Testimonial.objects.filter(approved=True)[:4]
        return context


class HomeHeroSlide(Orderable):
    page = ParentalKey("home.HomePage", on_delete=models.CASCADE, related_name="hero_slides")
    eyebrow = models.CharField(max_length=140, blank=True)
    heading = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    image = models.ForeignKey("wagtailimages.Image", on_delete=models.PROTECT, related_name="+")
    primary_label = models.CharField(max_length=80, blank=True)
    primary_url = models.CharField(max_length=350, blank=True)
    secondary_label = models.CharField(max_length=80, blank=True)
    secondary_url = models.CharField(max_length=350, blank=True)
    image_alt = models.CharField(max_length=220, blank=True)

    panels = [
        FieldPanel("eyebrow"), FieldPanel("heading"), FieldPanel("description"),
        FieldPanel("image"), FieldPanel("image_alt"),
        MultiFieldPanel([
            FieldPanel("primary_label"), FieldPanel("primary_url"),
            FieldPanel("secondary_label"), FieldPanel("secondary_url"),
        ], heading="Slide calls to action"),
    ]
