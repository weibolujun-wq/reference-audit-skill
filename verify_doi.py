"""Optional Crossref metadata check. Unreachable/missing records stay unresolved."""
import argparse
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from pathlib import Path
from cite import dump, library, norm

def check(row):
    raw=str(row.get("DOI","")).strip()
    doi=re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)","",raw,flags=re.I)
    out={"key":row["id"],"doi":doi}
    if not re.fullmatch(r"10\.\d{4,9}/\S+",doi):
        return dict(out,status="missing_or_invalid_doi")
    url="https://api.crossref.org/works/"+quote(doi,safe="")
    try:
        with urlopen(Request(url,headers={"User-Agent":"ReferenceAudit/1.0"}),timeout=8) as res:
            meta=json.load(res)["message"]
        title=(meta.get("title") or [""])[0]
        local=str(row.get("title",""))
        family=(meta.get("author") or [{}])[0].get("family","")
        own=(row.get("author") or [{}])[0].get("family","")
        year=(row.get("issued",{}).get("date-parts") or [[]])[0][:1]
        years=[d[0][0] for k in ("published","published-print","published-online") if (d:=meta.get(k,{}).get("date-parts")) and d[0]]
        flags=[]
        for name,left,right in [("DOI",doi,meta.get("DOI","")),("title",local,title),("first_author",own,family)]:
            if not left or not right or norm(left)!=norm(right): flags.append(name)
        if not year or year[0] not in years: flags.append("year")
        return dict(out,endpoint=url,status="review" if flags else "metadata_match",fields_to_review=flags,registry_title=title,registry_first_author=family,registry_years=years)
    except (HTTPError,URLError,OSError,ValueError,KeyError,IndexError) as exc:
        return dict(out,endpoint=url,status="unverified",reason=str(exc))

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("library",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args();dump(a.out,[check(r) for r in library(a.library)])
