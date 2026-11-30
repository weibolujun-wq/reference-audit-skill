"""Locate a copied quote without guessing an anchor, with ambiguity and local context."""
import argparse,json
from pathlib import Path
from index_paper import clean

def locate(index,quote,page=None):
    needle=clean(quote)
    if not needle:raise ValueError('An exact nonempty quote is required')
    matches=[]
    for b in index['blocks']:
        if page is not None and b['page']!=page:continue
        needle=quote if b.get("source_id") else clean(quote)
        text=b["text"] if b.get("source_id") else clean(b["text"])
        at=text.find(needle)
        while at>=0:
            matches.append(dict(anchor=b['id'],page=b['page'],section=b['section_hint'],start=at,end=at+len(needle),quote=needle,context=text[max(0,at-100):at+len(needle)+100]))
            at=text.find(needle,at+1)
    return matches

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('index',type=Path);ap.add_argument('quote');ap.add_argument('--page',type=int);a=ap.parse_args()
    hits=locate(json.loads(a.index.read_bytes()),a.quote,a.page)
    print(json.dumps(dict(total=len(hits),candidates=hits[:10]),ensure_ascii=False,indent=1))
