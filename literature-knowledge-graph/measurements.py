"""Bind numeric observations to their actual header, row and document version."""
from decimal import Decimal
import re
from index_paper import clean
from kg import evidence,key

NUMBER=re.compile(r"[-+−]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?%?")
def material_grids(index):
    grids={}
    for b in index["blocks"]:
        if b.get("kind")=="table_row":
            table,marker,row=b["id"].rpartition("-r")
            if marker and row.isdigit():grids.setdefault(table,[]).append((b,clean(b["text"])))
        elif "|" in b["text"] and "\n" in b["text"]:
            segment=0;active=False
            for line in b["text"].splitlines():
                if line.count("|")<2:active=False;continue
                if not active:segment+=1
                active=True
                if re.fullmatch(r"[\s|:\-]+",line):continue
                grids.setdefault(f"{b['id']}-grid{segment}",[]).append((b,clean(line)))
    return grids
def columns(line):return [v.strip() for v in line.strip().strip("|").split("|")]
def single(items,label):
    rows=list(items)
    if len(rows)!=1:raise ValueError(f"{label}: expected one match, found {len(rows)}")
    return rows[0]
def locator(ix,b,q):
    return evidence({"anchor":b["id"],"quote":q},{b["id"]:b})
def scalar_span(line,i):
    left=1 if line.startswith("|") else 0
    for value in line[left:].split("|")[:i]:left+=len(value)+1
    val=line[left:].split("|",1)[0]
    left+=len(val)-len(val.lstrip())
    return left,left+len(val.strip())
def add_table(g,index,pid,local,spec):
    grids=material_grids(index);names=spec["columns"];row_header=spec["row_header"]
    if not isinstance(names,list) or not names or len(set(names))!=len(names):raise ValueError("Give distinct metric column names")
    hits=[]
    for identity,rows in grids.items():
        if spec.get("table_id",identity)!=identity:continue
        for b,q in rows:
            hdr=columns(q)
            if b["page"]==spec["page"] and row_header in hdr and all(m in hdr for m in names):hits.append((identity,rows,b,q,hdr))
    table,rows,hb,hq,header=single(hits,"table header")
    selected=[row_header,*names]
    if any(header.count(v)!=1 for v in selected):raise ValueError("Duplicated header; select a table with unique leaf columns")
    di=header.index(row_header);doc=index["sha256"];h=locator(index,hb,hq)
    observations=[];issues=[]
    for k,label in spec["rows"].items():
        try:
            nid=local[k];n=g["nodes"][nid]
            if label not in [n["label"],*n["aliases"]]:raise ValueError("Row key must be a grounded name of the entity")
            rb,rq=single(((b,q) for b,q in rows if len(columns(q))>di and columns(q)[di]==label),"data row "+label)
            cells=columns(rq)
            if len(cells)!=len(header):raise ValueError("Header and row widths differ")
            rowref=locator(index,rb,rq)
        except (ValueError,KeyError) as e:
            issues.append({"row":label,"reason":str(e)});continue
        for metric in names:
            col=header.index(metric);value=cells[col]
            if not NUMBER.fullmatch(value):
                issues.append(dict(row=label,column=metric,raw=value,reason="Compound, missing or non-numeric cell"));continue
            start,end=scalar_span(rq,col)
            cell=dict(rowref,quote=value,start=rowref["start"]+start,end=rowref["start"]+end)
            if clean(rb["text"])[cell["start"]:cell["end"]]!=value:raise ValueError("Cell offset did not round trip")
            obs=dict(paper=pid,document=doc,table=table,subject=nid,label=label,column=metric,index=col+1,raw=value,
                     condition=hb["section_hint"],page=rb["page"],cell=cell,header=h,row=rowref)
            oid="v-"+key(doc,table,nid,metric);eid="e-"+key(oid,"measurement")
            node=dict(id=oid,document=doc,label=value,type="result",aliases=[],evidence=[h,rowref,cell],identifiers={})
            edge=dict(id=eid,source=nid,target=oid,type="has_result",basis="direct",document=doc,condition=metric,
                      evidence=[h,rowref,cell],measurement=oid,rationale="Value at the intersection of the labeled row and column.")
            observations.append((oid,obs,node,edge))
    for oid,obs,node,edge in observations:
        g["nodes"][oid]=node;g["edges"][edge["id"]]=edge;g.setdefault("measurements",{})[oid]=obs
    return issues
def answer(g,spec,membership,match):
    def observations(term):
        ids={membership[n["id"]] for n in match(g,term)}
        if len(ids)!=1:raise ValueError("Unknown or ambiguous entity: "+term)
        nid=next(iter(ids))
        return [o for o in g.get("measurements",{}).values() if membership[o["subject"]]==nid and o["column"]==spec["column"] and all(k not in spec or o[k]==spec[k] for k in ("paper","table","page"))]
    try:
        left=observations(spec["entity"])
        if not left:
            reasons=[r for r in g.get("review",[]) if r.get("kind")=="table" and r.get("column")==spec["column"] and r.get("row")==spec["entity"] and ("paper" not in spec or r.get("paper")==spec["paper"])]
            return dict(status="no_observation",scope=spec,reason="No numeric cell was verified in the requested scope.",unresolved=reasons)
        if "relative_to" not in spec:return dict(status="found_measurement",observations=left)
        right=observations(spec["relative_to"])
        a,b=single(((a,b) for a in left for b in right if (a["document"],a["table"],a["column"])==(b["document"],b["table"],b["column"])),"same-table comparison")
        if a["raw"].endswith("%")!=b["raw"].endswith("%"):raise ValueError("Incompatible displayed units")
        def dec(o):return Decimal(o["raw"].replace("−","-").rstrip("%"))
        return dict(status="computed_difference",operation="left minus right",difference=format(dec(a)-dec(b),"f"),
                    unit="percentage points" if a["raw"].endswith("%") else "displayed column units",observations=[a,b])
    except (ValueError,KeyError) as exc:return dict(status="cannot_determine",reason=str(exc),scope=spec)
