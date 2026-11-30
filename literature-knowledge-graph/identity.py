"""Group only reviewed equivalent entities, retaining each source record and evidence."""
import re
import unicodedata

def normal(name):
    s=" ".join(unicodedata.normalize("NFC",name).split())
    if re.fullmatch(r"[A-Za-z][A-Za-z -]+",s) and len(s)>=6 and (s.islower() or not s.isupper() or " " in s):
        return s.casefold()
    return s
def align(graph,local,proposals,reject):
    for item in proposals:
        try:
            left=graph['nodes'][local[item['local']]];right=graph['nodes'][item['existing']]
            if left['type']!=right['type'] or left['document']==right['document']:raise ValueError('Alignment needs the same type in different documents')
            from query import component
            ids1=left.get('identifiers',{});ids2=right.get('identifiers',{})
            group_ids={}
            for uid in component(graph,[left["id"],right["id"]]):
                for scheme,ident in graph["nodes"][uid].get("identifiers",{}).items():
                    group_ids.setdefault(scheme,set()).add(ident.casefold() if scheme=="doi" else ident)
            if any(len(vals)>1 for vals in group_ids.values()):
                raise ValueError("Contradictory intrinsic identifiers in the proposed equivalence group")
            if any(normal(ids1[k])!=normal(ids2[k]) for k in ids1.keys() & ids2.keys()):
                raise ValueError('Conflicting intrinsic identifiers')
            term=normal(item['shared'])
            same_id=any(a==b==item['shared'] for k,a in ids1.items() for b in [ids2.get(k)])
            common={normal(x) for x in [left['label'],*left['aliases']]} & {normal(x) for x in [right['label'],*right['aliases']]}
            if not same_id and (term not in common or len(term)<6 or re.fullmatch(r'[A-Z0-9-]+',term)):
                raise ValueError('Ambiguous short form, missing full name or unsupported identifier')
            if not item.get('reason','').strip():raise ValueError('Missing alignment rationale')
            if any({a["left"],a["right"]}=={left["id"],right["id"]} for a in graph["alignments"]):continue
            graph['alignments'].append(dict(left=left['id'],right=right['id'],shared=item['shared'],reason=item['reason'],
               evidence=[dict(document=n["document"],**ref) for n in (left,right) for ref in n['evidence']]))
        except (ValueError,KeyError,TypeError) as exc:reject('identity',item,exc)

def intrinsic(node,refs):
    out={};kind=node["type"]
    for scheme,value in node.get("identifiers",{}).items():
        allowed=(scheme=="doi" and kind in ("paper","dataset") and re.fullmatch(r"10\.\d{4,9}/\S+",value,re.I)) or (scheme=="orcid" and kind=="person" and re.fullmatch(r"\d{4}-\d{4}-\d{4}-\d{3}[\dX]",value))
        if not allowed or not any(value in r["quote"] and node["label"] in r["quote"] for r in refs):
            raise ValueError("Intrinsic ID must belong to this entity type and occur with its name in the evidence")
        out[scheme]=value
    return out
