"""Safe repeatable public editorial import, no WP accounts or transaction records."""
import re, json, html, hashlib
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse,unquote
from django.core.files import File
from django.utils.html import strip_tags
from wagtail.images import get_image_model
from wagtail.models import Site
from home.models import HomePage, HomeHeroSlide
from mission.models import (SectionIndexPage, StandardPage, ProgramPage, CampaignPage,
  TeamMemberPage, ArticlePage, EventPage, AlbumPage, AlbumPhoto, ImpactStoryPage,
  ContactPage, VolunteerPage, DonationPage, Partner)
root=Path('/home/lightworld/webapps/hope-wagtail')
src=Path('/home/lightworld/websites/hopeinspiringmission')
entries=json.loads((root/'var/wordpress_public.json').read_text())
uploads=src/'wp-content/uploads'
Image=get_image_model()
counts=dict(pages=0,images=0,slides=0,partners=0,skipped=0)
def plain(x,n=5000):
    v=html.unescape(strip_tags(x or ''))
    return re.sub(r'\s+',' ',v).strip()[:n]
def rich(e):
    raw=e.get('post_content','')
    if raw.startswith('[hope_original_layout') or not raw.strip():
        p=src/'wp-content/themes/herose-child/recovered-layouts'/(e.get('post_name','')+'.html')
        if p.exists():raw=p.read_text(errors='replace')
    return '<p>'+html.escape(plain(raw,2400) or 'Content archived from Hope Inspiring Mission, available for review and update by the mission team.')+'</p>'
def get_image(url,name):
    if not url:return None
    path=unquote(urlparse(url).path)
    if '/wp-content/uploads/' not in path:return None
    rel=path.split('/wp-content/uploads/',1)[-1]
    f=(uploads/rel).resolve()
    if not f.is_relative_to(uploads.resolve()) or not f.is_file() or f.suffix.lower() not in ('.jpeg','.jpg','.png','.webp'):return None
    existing=Image.objects.filter(title=name[:255]).first()
    if existing:return existing
    with f.open('rb') as stream:
        img=Image(title=name[:255],file=File(stream,name='hope-imports/'+f.name))
        img.save()
    counts['images']+=1
    return img
home=HomePage.objects.first()
if home is None:raise RuntimeError('Homepage not yet initialized')
home.title='Hope Inspiring Mission'
home.hero_intro='Do not just motivate, empower.'
home.about_heading='Real change begins when someone believes in you.'
home.about_text='Hope Inspiring Mission is a veteran-owned nonprofit founded in 2018. The mission helps strengthen families and communities through education, discipleship, mentorship and practical resources in Ghana and the United States.'
home.save()
def make(parent,cls,slug,title,summary='',body=None,cover=None,meta=None):
    existing=parent.get_children().filter(slug=slug).first()
    if existing:
        counts['skipped']+=1
        return existing.specific
    opts={'title':title[:250],'slug':slug[:240],'search_description':summary[:255]}
    if issubclass(cls,SectionIndexPage):
        opts['intro']=summary[:500];opts['section_kind']=(meta or {}).get('section_kind','programs')
    elif issubclass(cls, (StandardPage,ProgramPage,CampaignPage,TeamMemberPage,ArticlePage,EventPage,AlbumPage,ImpactStoryPage,ContactPage,VolunteerPage,DonationPage)):
        opts['summary']=summary[:1200];opts['body']=[('paragraph',body or '<p>Details will be published by the mission team.</p>')]
        opts['cover_image']=cover
    obj=cls(**opts)
    parent.add_child(instance=obj)
    obj.save_revision().publish()
    counts['pages']+=1
    return obj
section_config=[
('projects','Projects','programs'),
('causes','Causes','campaigns'),('team','Our Team','team'),
('news','News & Updates','news'),('events','Events','events'),
('gallery','Photo Gallery','gallery'),('stories','Impact Stories','stories')]
sections={}
for slug,title,kind in section_config:
    sections[slug]=make(home,SectionIndexPage,slug,title,meta={'section_kind':kind})
for slug,title,cls in [
 ('about-us','About Us',StandardPage),('donate','Donate',DonationPage),
 ('contact','Contact',ContactPage),('volunteer','Become a Volunteer',VolunteerPage),
 ('newsletter','Newsletter',StandardPage),('lodging','Lodging',StandardPage)]:
    e=next((x for x in entries if x['post_type']=='page' and x['post_name']==slug),None)
    make(home,cls,slug,title,plain(e.get('post_content',''),400) if e else '',rich(e) if e else None)
for e in entries:
    kind=e['post_type'];meta=e.get('meta',{});slug=e['post_name']
    title=plain(e['post_title'],220)
    if not title:continue
    if kind=='him_slide':
        if home.hero_slides.filter(heading=title).exists():counts['skipped']+=1;continue
        image=get_image(meta.get('_him_image'),title)
        if image is None:continue
        HomeHeroSlide.objects.create(
            page=home,heading=title,
            eyebrow=meta.get('_him_eyebrow','')[:140],
            description=(meta.get('_him_slide_text') or e.get('post_excerpt') or '')[:1000],
            image=image,image_alt=meta.get('_him_photo_alt','')[:220],
            primary_label=meta.get('_him_primary_text','')[:80],primary_url=meta.get('_him_primary_url','')[:350],
            secondary_label=meta.get('_him_secondary_text','')[:80],secondary_url=meta.get('_him_secondary_url','')[:350],
            sort_order=int(e.get('menu_order') or 0)
        );counts['slides']+=1;continue
    mapping={
      'him_project':(sections['projects'],ProgramPage),'him_campaign':(sections['causes'],CampaignPage),
      'him_person':(sections['team'],TeamMemberPage),'post':(sections['news'],ArticlePage),
      'him_event':(sections['events'],EventPage),'him_gallery':(sections['gallery'],AlbumPage),
      'him_story':(sections['stories'],ImpactStoryPage)}
    if kind=='him_partner':
        if not Partner.objects.filter(name=title).exists():
            Partner.objects.create(name=title,logo=get_image(meta.get('_him_image'),title))
            counts['partners']+=1
        continue
    if kind not in mapping:continue
    parent,cls=mapping[kind]
    if kind=='post' and slug.startswith('him-'):slug=slug[4:]
    image=get_image(meta.get('_him_image'),title)
    page=make(parent,cls,slug,title,plain(e.get('post_excerpt'),390),rich(e),image)
    if kind=='him_project':
        page.location=meta.get('_him_location','')
        page.project_status=meta.get('_him_status','')
    if kind=='him_person':page.role=meta.get('_him_role','Team member')
    if kind=='him_event':page.venue=meta.get('_him_venue','')
    if kind=='post':
        try:page.published_date=date.fromisoformat(e['post_date'][:10])
        except Exception:pass
    page.save()
home.save_revision().publish()
site=Site.objects.filter(is_default_site=True).first()
if site:
    site.root_page=home;site.hostname='hope-staging.lightworldtech.com';site.port=443;site.site_name='Hope Mission Staging';site.save()
print('IMPORT SUMMARY',json.dumps(counts))
