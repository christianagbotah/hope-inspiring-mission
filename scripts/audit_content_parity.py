#!/usr/bin/env python3
"""Read-only SEO permalink audit across migrated public WordPress content."""
import json
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError

ROOT=Path(__file__).resolve().parent.parent
SOURCE=ROOT/"var/wordpress_public.json"
OUT=ROOT/"var/qa/legacy-audit.json"
SITE="https://hope-staging.163.245.212.15.sslip.io"
MAPPING={
    "him_person":"/team/{slug}/",
    "him_project":"/project/{slug}/",
    "him_campaign":"/donations/{slug}/",
    "him_event":"/event/{slug}/",
    "him_story":"/impact-story/{slug}/",
    "him_gallery":"/gallery/{slug}/",
    "post":"/{slug}/",
    "page":"/{slug}/",
}
def legacy_path(entry):
    typ=entry["post_type"]
    if typ=="page" and entry["post_name"]=="mission-home-recovery":return "/"
    if typ not in MAPPING:return None
    return MAPPING[typ].format(slug=entry["post_name"])
def request(entry):
    path=legacy_path(entry)
    if not path:return None
    try:
        with urlopen(Request(SITE+path,headers={"User-Agent":"Hope QA permalink audit"}),timeout=14) as r:
            code=r.status
            target=urlparse(r.url).path
            text=r.read(100000).decode("utf-8",errors="replace")
            heading=bool(re.search(r"<h1(?:\s[^>]*)?>",text,re.I))
            canonical=bool(re.search(r'<link\s+rel="canonical"',text,re.I))
            robots="noindex" in text[:4500]
            result={"type":entry["post_type"],"source_slug":entry["post_name"],"path":path,
              "status":code,"final_path":target,"h1":heading,"canonical":canonical,"noindex":robots}
    except HTTPError as err:
        result={"type":entry["post_type"],"source_slug":entry["post_name"],"path":path,"status":err.code,"error":str(err)}
    except (URLError,TimeoutError) as err:
        result={"type":entry["post_type"],"source_slug":entry["post_name"],"path":path,"status":0,"error":str(err)}
    return result
def main():
    entries=json.loads(SOURCE.read_text())
    selected=[e for e in entries if legacy_path(e)]
    results=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures=[pool.submit(request,e) for e in selected]
        for f in as_completed(futures):
            result=f.result()
            if result:results.append(result)
    results.sort(key=lambda x:(x["type"],x["path"]))
    status=Counter(r["status"] for r in results)
    faulty=[r for r in results if r["status"]!=200 or not r.get("h1") or not r.get("canonical")]
    detail={"total":len(results),"statuses":dict(status),"non_200_or_missing_metadata":faulty,"results":results}
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps(detail,indent=2))
    print("LEGACY_PUBLIC_URLS",len(results),"HTTP",dict(status),"NON_200_OR_MISSING_METADATA",len(faulty))
    for r in faulty:print(r["status"],r["type"],r["path"],"to",r.get("final_path",""),"title",r.get("h1"),"canonical",r.get("canonical"))
    print("REPORT",OUT)
    if any(r["status"] not in (200,301,302) for r in results):return 1
    return 0
if __name__=="__main__":sys.exit(main())
