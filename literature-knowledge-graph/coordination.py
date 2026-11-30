"""Recover unambiguous coordinated clauses while retaining their literal source spans."""
import re
from edgecheck import ACTIVE, NEG, HEDGE, ATTRIBUTION, spans, guard

def participants(s,nodes):return [(k,n) for k,n in nodes.items() if spans(n,s)]
def coordinated(s,ref,nodes,explicit):
    # These qualifiers can govern a whole coordination, including later conjuncts.
    if NEG.search(s) or HEDGE.search(s) or ATTRIBUTION.search(s):return []
    connectors=list(re.finditer(r"\s+(?:and|and then)\s+|，(?:而|且)|；",s,re.I))
    if not connectors:return []
    out=[];cuts=[0]+[m.end() for m in connectors];ends=[m.start() for m in connectors]+[len(s)]
    pieces=[]
    for lo,hi in zip(cuts,ends):
        phrase=s[lo:hi].strip()
        local=participants(phrase,nodes)
        if len(local)!=2:break
        offset=ref["start"]+lo+len(s[lo:hi])-len(s[lo:hi].lstrip())
        pieces.append((phrase,dict(ref,quote=phrase,start=offset),local))
    if len(pieces)==len(cuts):
        for phrase,ev,local in pieces:
            for (a,left),(b,right) in (local,local[::-1]):
                for kind in ("uses","evaluated_on","measured_by"):
                    if (a,b,kind) in explicit:continue
                    r={"from":a,"to":b,"type":kind,"basis":"direct","evidence":[ev]}
                    try:guard(left,right,r,[ev])
                    except ValueError:continue
                    out.append(r)
        return out
    # Strict list form: A uses B and C. All mentions and the directional cue
    # must be unique. Keep the full original clause for elliptical objects.
    seen=participants(s,nodes)
    if len(seen)!=3 or len(connectors)!=1:return []
    entries=[]
    for k,n in seen:
        hits=sorted(set(spans(n,s)))
        if len(hits)!=1:return []
        entries.append((*hits[0],k,n))
    entries.sort(key=lambda x:x[0])
    left,mid,right=entries
    join=s[mid[1]:right[0]].strip().casefold()
    if join not in ("and","和","及","与") or s[right[1]:].strip(" .,;。；"):return []
    cues=list(re.finditer(ACTIVE["uses"],s,re.I))
    if len(cues)!=1 or not left[1]<=cues[0].start()<cues[0].end()<=mid[0]:return []
    for other in (mid,right):
        if (left[2],other[2],"uses") not in explicit:
            out.append({"from":left[2],"to":other[2],"type":"uses","basis":"direct","evidence":[ref]})
    return out
