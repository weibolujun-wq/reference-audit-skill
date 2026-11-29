"""Extract a numbered reference section and infer conservative record identities."""
import re
from collections import Counter
from cite import canonicalize, norm
from markers import protected, overlaps

HEADING=re.compile(r"(?im)^(?P<level>#{1,6}\s+)?(?:references|bibliography|参考文献)[ \t]*[:：]?[ \t]*$")
ENTRY=re.compile(r"(?m)^\s*(?:\[(\d+)\]|(\d+)[.)、])\s+")
NEXT=re.compile(r"(?m)^#{1,6}\s+.+$|^(?:附录|Appendix\b|Acknowledg(?:e)?ments\b).*$",re.I|re.M)
DOI=re.compile(r"10\.\d{4,9}/[-._;()/:A-Z0-9]+",re.I)
def dois(text):
    result=set()
    for m in DOI.finditer(text):
        value=m[0].lower().rstrip('.,;')
        while value.endswith(")") and value.count(")")>value.count("("):value=value[:-1]
        result.add(value)
    return result

def extract(text):
    spans=protected(text)
    heads=[m for m in HEADING.finditer(text) if not overlaps(*m.span(),spans)]
    if not heads:return text,None
    if len(heads)>1:raise ValueError("Multiple bibliography sections; identify the intended scope first")
    h=heads[0];end=len(text)
    for m in NEXT.finditer(text,h.end()):
        if not overlaps(*m.span(),spans):
            end=m.start();break
    section=text[h.end():end]
    return text[:h.start()]+text[end:],dict(start=h.start(),end=end,heading=h[0].strip(),text=section,content_start=h.end())

def identify(section,records):
    rows,aliases,_,_=canonicalize(records)
    index=[]
    for k,r in rows.items():
        title=norm(str(r.get("title") or ""))
        names=r.get("author") or [{}]
        family=norm(str(names[0].get("family") or names[0].get("literal") or ""))
        dates=(r.get("issued") or {}).get("date-parts") or [[]]
        year=str(dates[0][0]) if dates[0] else ""
        index.append((aliases[k],title,family,year,dois(str(r.get("DOI","")))))
    notes=[];mapping={}
    if section is None:return mapping,notes
    text=section['text']
    if not text.strip():return mapping,notes
    matches=list(ENTRY.finditer(text))
    counts=Counter(m[1] or m[2] for m in matches)
    if not matches or text[:matches[0].start()].strip():
        notes.append(dict(reason="Reference prose requires manual mapping",original=text[:matches[0].start()] if matches else text))
    for i,m in enumerate(matches):
        stop=matches[i+1].start() if i+1<len(matches) else len(text)
        original=text[m.end():stop].strip(); number=m[1] or m[2]
        normalized=norm(original); identifiers=dois(original)
        by_title={k for k,t,f,y,d in index if len(t)>=10 and t in normalized}
        by_doi={k for k,t,f,y,d in index if identifiers & d}
        corroborated={k for k,t,f,y,d in index if k in by_title and f and f in normalized and y and re.search(r"(?<!\d)"+re.escape(y)+r"(?!\d)",original)}
        candidates=(by_doi & by_title) if identifiers else corroborated
        note=dict(number=number,original=original,source_offset=section['content_start']+m.end(),
                  doi_candidates=sorted(by_doi),title_candidates=sorted(by_title))
        if len(candidates)==1 and counts[number]==1 and len(identifiers)<=1:
            key=next(iter(candidates));mapping[number]=key
            note.update(key=key,basis="DOI and title" if identifiers else "title, first author and year")
        else:note['reason']="Duplicate numbering, missing metadata, ambiguous record or identity conflict"
        notes.append(note)
    return mapping,notes
