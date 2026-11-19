import os, django, json, sys
from urllib.parse import urlparse
os.environ.setdefault("DJANGO_SETTINGS_MODULE","himsite.settings.production")
django.setup()
from wagtail.models import Site, Page
from home.models import HomePage, HomeHeroSlide
from mission.models import SectionIndexPage, ProgramPage, TeamMemberPage, CampaignPage, Enquiry, NewsletterSubscriber, SubmissionAttempt
from wagtail.images import get_image_model
from django.test import Client
from django.conf import settings
print("DB",settings.DATABASES["default"]["ENGINE"],settings.DATABASES["default"]["NAME"])
print("PAGE_COUNTS",json.dumps({"all":Page.objects.count(),"programs":ProgramPage.objects.count(),"teams":TeamMemberPage.objects.count(),"campaigns":CampaignPage.objects.count(),"slides":HomeHeroSlide.objects.count(),"media":get_image_model().objects.count()}))
home=HomePage.objects.first()
if home is None: raise RuntimeError("Missing homepage")
for slide in home.hero_slides.all():
    changed=False
    for name in ("primary_url","secondary_url"):
        url=getattr(slide,name)
        parsed=urlparse(url or "")
        if parsed.hostname in ("www.hopeinspiringmission.org","hopeinspiringmission.org"):
            setattr(slide,name,parsed.path or "/")
            changed=True
    if changed:slide.save()
site=Site.objects.filter(is_default_site=True).first()
print("SITE",site.hostname,site.root_page.title)
print("HERO",list(home.hero_slides.order_by("sort_order").values_list("heading",flat=True)))
client=Client(raise_request_exception=False,enforce_csrf_checks=True)
urls=["/","/about-us/","/projects/","/projects/computer-literacy/","/causes/","/team/","/news/","/gallery/","/contact/","/volunteer/","/donate/","/newsletter/","/admin/login/","/healthz/","/robots.txt","/sitemap.xml","/static/css/site.css","/static/css/slider.css"]
bad=[]
for path in urls:
    response=client.get(path,HTTP_HOST="hope-staging.lightworldtech.com",secure=True)
    print("HTTP",response.status_code,path,len(response.content) if not response.streaming else -1)
    if response.status_code!=200:bad.append((path,response.status_code,response.content[:180].decode(errors="replace")))
r=client.get("/contact/",HTTP_HOST="hope-staging.lightworldtech.com",secure=True)
token=client.cookies.get("csrftoken")
print("CSRF_PRESENT",bool(token))
if token and r.status_code==200:
    form=client.post("/api/contact/",data={"kind":"contact","name":"Staging QA","email":"qa@example.invalid","subject":"QA form","message":"A test enquiry from automated staging QA.","consent":"on"},HTTP_HOST="hope-staging.lightworldtech.com",HTTP_X_CSRFTOKEN=token.value,HTTP_REFERER="https://hope-staging.lightworldtech.com/contact/",secure=True)
    print("CONTACT_POST",form.status_code,form.get("Location",""))
    if form.status_code!=302:bad.append(("contact form",form.status_code,form.content[:150].decode(errors="replace")))
    Enquiry.objects.filter(email="qa@example.invalid").delete()
    SubmissionAttempt.objects.filter(key__isnull=False).delete()
if bad:
    print("ERRORS",json.dumps(bad))
    sys.exit(2)
print("ALL_STAGING_QA_CHECKS_PASSED")
