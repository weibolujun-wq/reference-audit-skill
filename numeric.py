"""Resolve numeric citation groups against an explicit old-number crosswalk."""
import json
import re
import sys
from pathlib import Path
from cite import dump

def numbers(marker):
    if not re.fullmatch(r"\[[0-9\s,，;；–—-]+\]",marker):
        return []
    out=[]
    for segment in re.split(r"[,，;；]", marker[1:-1]):
        pair=[int(s.strip()) for s in re.split(r"[–—-]",segment)]
        lo, hi=pair[0],pair[-1]
        if len(pair)>2 or lo<1 or lo>hi or hi-lo>1000:
            raise ValueError("Invalid citation range: "+marker)
        out.extend(range(lo,hi+1))
    return out

def apply(plan,crosswalk):
    for a in plan["anchors"]:
        if a.get("action")!="review":
            continue
        try:
            seq=numbers(a["original"])
        except ValueError:
            a.update(reason="Invalid legacy range; check original reference list", review_label=True)
            continue
        if seq and all(str(n) in crosswalk for n in seq):
            keys=[crosswalk[str(n)] for n in seq]
            a.update(action="replace",links=[dict(key=k,support="unassessed") for k in keys],
                     reason="Original numbered bibliography: "+", ".join(map(str,seq)))
        elif seq:
            missing=[str(n) for n in seq if str(n) not in crosswalk]
            a.update(reason="Missing or ambiguous legacy number: "+", ".join(missing),review_label=True,
                     missing_numbers=missing,resolved_candidates={str(n):crosswalk[str(n)] for n in seq if str(n) in crosswalk})
    return plan

if __name__=="__main__":
    plan, mapping, out=map(Path,sys.argv[1:])
    dump(out,apply(json.loads(plan.read_bytes()),json.loads(mapping.read_bytes())))
