"""Retrieve candidate source passages from a local paper, keeping line locators."""
import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

def terms(s):
    parts=re.findall(r"[a-z0-9][a-z0-9-]*|[\u3400-\u9fff]+",s.lower())
    return [t for part in parts for t in ([part[i:i+2] for i in range(max(1,len(part)-1))] if '\u3400'<=part[0]<='\u9fff' else [part])]

def search(text, query, limit):
    lines=text.splitlines(); docs=[]
    for i,line in enumerate(lines):
        if line.strip():
            raw="\n".join(lines[i:i+3])
            docs.append((i,raw,Counter(terms(raw))))
    freq=Counter(t for _,_,words in docs for t in words)
    q=set(terms(query)); out=[]
    for i,raw,words in docs:
        score=sum(math.log1p((len(docs)-freq[t]+0.5)/(freq[t]+0.5))*words[t]/(words[t]+1) for t in q & words.keys())
        if score: out.append((score,i,raw))
    hits=[]
    for score,i,raw in sorted(out,key=lambda a:(-a[0],a[1])):
        if all(abs(i-(h['line']-1))>=3 for h in hits):
            hits.append(dict(line=i+1,quote=raw,retrieval_score=round(score,3)))
        if len(hits)>=limit:break
    return hits

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument('source',type=Path); p.add_argument('query');p.add_argument('--limit',type=int,default=4)
    a=p.parse_args();print(json.dumps(search(a.source.read_text(encoding='utf-8'),a.query,a.limit),ensure_ascii=False,indent=2))
