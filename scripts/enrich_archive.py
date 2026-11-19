"""Populate historical photos, album content, old URL redirects and page details."""
import os, re, html, json, hashlib
from pathlib import Path
from urllib.parse import urlparse, unquote
import django
os.environ.setdefault("DJANGO_SETTINGS_MODULE","himsite.settings.production")
django.setup()

from django.core.files import File
from wagtail.images import get_image_model
from wagtail.models import Collection, Site
from wagtail.contrib.redirects.models import Redirect
from home.models import HomePage
from mission.models import (AlbumPage, AlbumPhoto, StandardPage, SectionIndexPage,
                           Testimonial, SiteIdentity)

ROOT=Path("/home/lightworld/webapps/hope-wagtail")
UP=Path("/home/lightworld/websites/hopeinspiringmission/wp-content/uploads")
SOURCE=json.loads((ROOT/"var/wordpress_public.json").read_text())
site=Site.objects.get(is_default_site=True)
home=HomePage.objects.first()
Img=get_image_model()
counts={"media":0,"album_photos":0,"redirects":0,"testimonials":0,"pages":0,"skipped":0}
CollectionRoot=Collection.get_first_root_node()
archive=Collection.objects.filter(name="Hope Mission — Historical Media").first()
if not archive:archive=CollectionRoot.add_child(name="Hope Mission — Historical Media")

known={}
for item in Img.objects.all():
    if item.file_hash:known[item.file_hash]=item

def as_image(f):
    f=f.resolve()
    if not f.is_relative_to(UP.resolve()) or not f.is_file() or f.stat().st_size > 12000000:return None
    digest=hashlib.sha256(f.read_bytes()).hexdigest()
    if digest in known:return known[digest]
    title=re.sub(r"[_-]+"," ",f.stem).strip() or "Hope Mission Photograph"
    try:
        with f.open("rb") as handle:
            obj=Img(title=title[:255],collection=archive,file=File(handle,name="hope-archive/"+f.name))
            obj.save()
        known[digest]=obj
        counts["media"]+=1
        return obj
    except Exception as exc:
        print("SKIP_BAD_IMAGE",str(f.relative_to(UP)),type(exc).__name__)
        return None

for year in ("2017","2020","2021","2022","2026"):
    directory=UP/year
    if not directory.exists():continue
    for path in sorted(directory.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in (".jpg",".jpeg",".png",".webp"):continue
        match=re.match(r"^(.*)-[0-9]+x[0-9]+$",path.stem)
        if match and path.with_name(match.group(1)+path.suffix).exists():continue
        as_image(path)

for entry in SOURCE:
    if entry["post_type"]!="him_gallery":continue
    album=AlbumPage.objects.filter(slug=entry["post_name"]).first()
    if not album:continue
    links=re.findall(r'<img\b[^>]*\bsrc=["\']([^"\']+)["\']',entry.get("post_content",""),flags=re.I)
    for n, url in enumerate(links):
        relative=unquote(urlparse(url).path).split("/wp-content/uploads/")[-1]
        if relative == unquote(urlparse(url).path):continue
        path=UP/relative
        if not path.exists():continue
        picture=as_image(path)
        if picture is None or album.photos.filter(image=picture).exists():continue
        AlbumPhoto.objects.create(page=album,image=picture,caption=album.title+" — historical archive",sort_order=n)
        counts["album_photos"]+=1
    album.save_revision().publish()

privacy=next((x for x in SOURCE if x["post_type"]=="page" and x["post_name"]=="privacy-policy"),None)
if privacy and not home.get_children().filter(slug="privacy-policy").exists():
    clean=re.sub(r'<[^>]*>'," ",privacy.get("post_content",""))
    clean=re.sub(r"\s+"," ",html.unescape(clean)).strip()
    p=StandardPage(title="Privacy Policy",slug="privacy-policy",summary="How Hope Inspiring Mission uses personal information submitted through this website.",body=[("paragraph","<p>"+html.escape(clean)+"</p>")])
    home.add_child(instance=p)
    p.save_revision().publish()
    counts["pages"]+=1

old_to_new={
 "what-we-do":"/projects/",
 "computer-literacy-classes":"/projects/computer-literacy/",
 "men-of-joshua-moj-discipleship-program":"/projects/men-of-joshua/",
 "fish-dam-project":"/projects/fish-dam/",
 "sanga-school-project":"/projects/sanga-school/",
 "meet-the-educators":"/news/meet-the-educators/",
 "computer-presentation":"/news/computer-presentation/",
 "sponsoring-shs-student":"/news/sponsoring-shs-student/",
 "mission-home-recovery":"/",
 "project/computer-literacy":"/projects/computer-literacy/",
 "project/men-of-joshua":"/projects/men-of-joshua/",
 "project/fish-dam":"/projects/fish-dam/",
 "project/sanga-school":"/projects/sanga-school/",
 "donations/education-for-every-child":"/causes/education-for-every-child/",
 "donations/hope-for-a-better-future":"/causes/hope-for-a-better-future/",
 "donations/volunteers-serving-food":"/causes/volunteers-serving-food/",
 "event/moj-classes-2021":"/events/moj-classes-2021/",
 "impact-story/historical-donors-and-supporters":"/stories/historical-donors-and-supporters/",
 "him-meet-the-educators":"/news/meet-the-educators/",
 "him-computer-presentation":"/news/computer-presentation/",
 "him-sponsoring-shs-student":"/news/sponsoring-shs-student/"
}
for old,new in old_to_new.items():
    source="/"+old.strip("/")+"/"
    if Redirect.objects.filter(site=site,old_path=source).exists():counts["skipped"]+=1;continue
    Redirect.objects.create(site=site,old_path=source,redirect_link=new,is_permanent=True)
    counts["redirects"]+=1

for entry in SOURCE:
    if entry["post_type"]!="him_testimonial":continue
    name=html.unescape(entry["post_title"]).strip()
    quote=re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>"," ",entry["post_content"]))).strip()
    if not name or not quote or Testimonial.objects.filter(name=name).exists():continue
    Testimonial.objects.create(name=name,quote=quote,attribution=entry.get("meta",{}).get("_him_role",""),approved=True)
    counts["testimonials"]+=1

intros={
 'projects':'Education, discipleship, mentorship and practical community support in Ghana and beyond.',
 'causes':'Support the community initiatives at the heart of our mission. Goals and fundraising progress require verified updates.',
 'team':'Meet the volunteers and leaders who give their time and resources to the mission.',
 'news':'Historical news and mission updates, with new stories published by our editorial team.',
 'gallery':'Photos preserved from outreach, education and discipleship programmes.',
 'events':'Find confirmed upcoming activities and browse our historical programme calendar.',
 'stories':'Stories and acknowledgements from the mission’s historical records.'
}
for slug,desc in intros.items():
    page=SectionIndexPage.objects.filter(slug=slug).first()
    if not page:continue
    if not page.intro:page.intro=desc
    if not page.search_description:page.search_description=desc[:155]
    page.save()
home.seo_title="Hope Inspiring Mission | Education, Discipleship & Empowerment"
home.search_description="Hope Inspiring Mission supports education, community empowerment, mentoring and discipleship in Ghana and the United States."
if not home.about_image:
    f=UP/"2026/11/hope-recovered-gallery/discipleship-class-20200802.jpg"
    home.about_image=as_image(f)
if not home.volunteer_image:
    f=UP/"2026/11/hope-recovered-gallery/discipleship-community-event.jpg"
    home.volunteer_image=as_image(f)
home.save()
home.save_revision().publish()
identity,created=SiteIdentity.objects.get_or_create(site=site)
if not identity.mission:identity.mission="Empowerment to the individual and to the world."
if not identity.vision:identity.vision="Making life better for others is the drive."
if not identity.philosophy:identity.philosophy="We believe in unity and reaching out to the less privileged."
if not identity.footer_text:identity.footer_text="Supporting education, discipleship and community empowerment in Ghana and beyond."
identity.save()
print("ARCHIVE_IMPORT_COMPLETED",json.dumps(counts))
