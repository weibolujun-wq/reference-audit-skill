"""Extract a scoped, evidence-bearing graph from paper files and a topic vocabulary."""
import argparse
import itertools
import json
import re
from pathlib import Path

from edgecheck import clauses,guard,occurrences,spans,NEG,HEDGE,ATTRIBUTION
from index_paper import clean,index
from kg import build,node_id,read,write,TYPES
from locate import locate
from query import candidates as node_matches,component,query
from identity import align, keep_separate
from conflicts import conflicts
from export_graphml import export
from coordination import coordinated
from answer_text import render
from native import material
from measurements import add_table,answer as measurement_answer

def grounded(indexed,raw):
    ref={"quote":raw} if isinstance(raw,str) else dict(raw)
    if ref.get("source_id") and ref["source_id"]!=indexed.get("source_id"):
        raise ValueError("Citation belongs to another source")
    if ref.get("paragraph_id") is not None:
        bid=str(ref["paragraph_id"])
        if bid not in {b["id"] for b in indexed["blocks"]}:raise ValueError("Unknown paragraph_id: "+bid)
        if "anchor" in ref and ref["anchor"]!=bid:raise ValueError("Mismatched paragraph and anchor")
        ref["anchor"]=bid
    if "anchor" in ref:return ref
    hits=locate(indexed,ref["quote"],ref.get("page"))
    if "start" in ref:hits=[h for h in hits if h["start"]==ref["start"]]
    if len(hits)!=1:raise ValueError(f"Quote has {len(hits)} possible locations; give page, anchor or exact offset")
    return {k:hits[0][k] for k in ("anchor","quote","start")}

def passages(indexed):
    for block in indexed["blocks"]:
        txt=block["text"] if block.get("source_id") else clean(block["text"]);cursor=0
        for part in clauses(txt):
            s=part.strip()
            if not s:continue
            offset=txt.find(s,cursor)
            if offset<0:continue
            cursor=offset+len(s)
            yield s,dict(anchor=block["id"],quote=s,start=offset)

def extract(paper,ix):
    nodes={};errors=[];opportunities=[];rels=[]
    sentences=list(passages(ix));spec=paper.get("terms",[])
    for term in spec:
        try:
            k,name=term["key"],term["label"]
            if not k or not name or k in nodes or term["type"] not in TYPES:raise ValueError("Invalid or duplicate entity specification")
            refs=[grounded(ix,x) for x in term.get("evidence",[])]
            if not refs:
                ref=next((ref for s,ref in sentences if occurrences(name,s)),None)
                if ref is None: raise ValueError("Label absent from indexed source")
                refs=[ref]
            aliases=[]
            for a in term.get("aliases",[]):
                if a==name:continue
                if term.get("evidence") and any(occurrences(a,r["quote"]) for r in refs):
                    aliases.append(a);continue
                pattern=re.escape(name)+r"\s*[（(]\s*"+re.escape(a)+r"\s*[)）]"
                hit=next((r for s,r in sentences if re.search(pattern,s)),None)
                if hit:
                    aliases.append(a)
                    if hit not in refs:refs.append(hit)
                else:errors.append(dict(kind="alias",input=a,reason="No definition with this full name in source"))
            nodes[k]=dict(key=k,label=name,type=term["type"],aliases=aliases,evidence=refs,identifiers=term.get("identifiers",{}))
        except (ValueError,KeyError,TypeError) as e:errors.append(dict(kind="entity",input=term,reason=str(e)))
    explicit=set()
    for item in paper.get("relations",[]):
        try:
            r=dict(item,evidence=[grounded(ix,v) for v in item["evidence"]])
            rels.append(r);explicit.add((r["from"],r["to"],r["type"]))
        except (ValueError,KeyError,TypeError) as e:errors.append(dict(kind="relation",input=item,reason=str(e)))
    if paper.get("discover",True):
        for s,ref in sentences:
            seen=[(k,n) for k,n in nodes.items() if spans(n,s)]
            if len(seen)<2:continue
            if len(seen)>2:
                recovered=coordinated(s,ref,nodes,explicit)
                if recovered:
                    rels.extend(recovered)
                    continue
                if len(opportunities)<50:opportunities.append(dict(reason="Multiple possible endpoints; read the clause",evidence=ref))
                continue
            if NEG.search(s) or HEDGE.search(s) or ATTRIBUTION.search(s):
                if len(opportunities)<50:opportunities.append(dict(reason="Negation, attribution or uncertainty needs a separate verdict",entities=[n["label"] for k,n in seen],evidence=ref))
            for (a,left),(b,right) in itertools.permutations(seen):
                for rel in ("uses","evaluated_on","measured_by"):
                    if (a,b,rel) in explicit:continue
                    r={"from":a,"to":b,"type":rel,"basis":"direct","evidence":[ref]}
                    try:guard(left,right,r,[ref])
                    except ValueError:continue
                    rels.append(r)
    return {"sha256":ix["sha256"],"entities":list(nodes.values()),"relations":rels},errors,opportunities

def canonical(g):
    membership={};groups=[]
    for nid in g["nodes"]:
        if nid in membership:continue
        comp=component(g,[nid]);membership.update({n:nid for n in comp})
        members=[g["nodes"][n] for n in sorted(comp)]
        groups.append(dict(id=nid,label=g["nodes"][nid]["label"],type=g["nodes"][nid]["type"],
                           source_nodes=[n["id"] for n in members],identifiers=[n["identifiers"] for n in members if n.get("identifiers")],
                           aliases=sorted({a for n in members for a in [n["label"],*n["aliases"]]}),
                           evidence=[dict(document=n["document"],**r) for n in members for r in n["evidence"]]))
    return groups,membership

def ask(g,spec,membership):
    if "measurement" in spec:return measurement_answer(g,spec["measurement"],membership,node_matches)
    if "path" not in spec:
        fields={k:spec[k] for k in ("entity","relation","direction","condition","basis","target") if k in spec}
        if fields.get("direction","out") not in ("in","out"):raise ValueError("direction must be in or out")
        return query(g,**fields)
    start=spec["entity"];target=spec["target"];steps=spec["path"]
    if not isinstance(steps,list) or not 1<=len(steps)<=3:raise ValueError("A path must have one to three explicit relation types")
    ids=[]
    for value in (start,target):
        choices={membership[n["id"]] for n in node_matches(g,value)}
        if len(choices)!=1:return {"status":"ambiguous_entity" if choices else "no_entity","term":value,"candidates":sorted(choices)}
        ids.append(next(iter(choices)))
    basis=spec.get("basis","direct");direction=spec.get("direction","out")
    if basis not in ("direct","reported","inference","any") or direction not in ("out","in"):
        raise ValueError("Unsupported path basis or direction")
    origin,end=("source","target") if direction=="out" else ("target","source")
    ordered={}
    for edge in g["edges"].values():
        if basis!="any" and edge["basis"]!=basis:continue
        if "condition" in spec and edge["condition"]!=spec["condition"]:continue
        ordered.setdefault((membership[edge[origin]],edge["type"]),[]).append(edge)
    paths=[];count=0;truncated=False
    def visit(n,chain,visited):
        nonlocal count,truncated
        if len(chain)==len(steps):
            if n==ids[1]:paths.append(chain)
            return
        for e in ordered.get((n,steps[len(chain)]),[]):
            if count>=5000 or len(paths)>=50:truncated=True;return
            count+=1
            nxt=membership[e[end]]
            if nxt not in visited:visit(nxt,chain+[e],visited|{nxt})
    visit(ids[0],[],{ids[0]})
    nodes={k for path in paths for e in path for k in [e["source"],e["target"]]}
    return dict(status="found_path" if paths else "partial_search" if truncated else "no_supported_path",paths=paths,
                nodes=[g["nodes"][k] for k in sorted(nodes)],truncated=truncated,
                interpretation="Each hop is documented separately; a path does not establish a direct or causal edge.")

def run(manifest,out):
    job=read(manifest);out.mkdir(parents=True,exist_ok=False)
    g=dict(nodes={},edges={},documents={},alignments=[],conflicts=[],review=[])
    indexes={};locals_={};pending=[];errors=[];queue=[];paper_ids=set()
    for paper in job["papers"]:
        pid=paper["id"]
        if pid in paper_ids or not re.fullmatch(r"[a-zA-Z0-9_-]+",pid):raise ValueError("Paper IDs must be distinct and filename safe")
        paper_ids.add(pid)
        try:
            path=manifest.parent/paper["file"]
            if path.name.endswith(".index.json"):
                ix=read(path)
                if not ix.get("source_id") or ix["source_id"]!=paper.get("source_id"):raise ValueError("Use the matching source index and source_id")
            elif path.suffix.lower() in (".json",".xml"):
                ix=material(path,paper.get("source_id"),paper,paper.get("aggregate",False))
            else:ix=index(path)
            if ix.get("source_id") and any(ix["source_id"]==v.get("source_id") for v in indexes.values()):raise ValueError("Same source_id already included")
            def paper_doi(index):
                return str(index.get("metadata",{}).get("doi","")).strip().lower().removeprefix("https://doi.org/")
            if paper_doi(ix) and any(paper_doi(ix)==paper_doi(v) for v in indexes.values()):raise ValueError("Duplicate paper DOI")
            if ix.get("locator_type")=="paragraph" and paper.get("pages"):raise ValueError("Paragraph-indexed inputs have no physical PDF page filter")
            if not ix["blocks"]:raise ValueError("No readable blocks")
            if paper.get("pages"):
                pages=paper["pages"]
                if not isinstance(pages,list) or any(type(n) is not int or n<1 for n in pages):raise ValueError("Pages must be positive physical page numbers")
                ix=dict(ix,scope_pages=pages,blocks=[b for b in ix["blocks"] if b["page"] in pages])
                if not ix["blocks"]:raise ValueError("No readable blocks in requested pages")
            anno,issues,hints=extract(paper,ix)
            write(out/"indexes"/(pid+".json"),ix);write(out/"annotations"/(pid+".json"),anno)
            candidate=build(ix,anno,g);g=candidate;indexes[pid]=ix
            g["documents"][ix["sha256"]]["scope_pages"]=ix.get("scope_pages",None if ix.get("locator_type")=="paragraph" else "all")
            locals_[pid]={n["key"]:node_id(ix["sha256"],n["type"],n["key"]) for n in anno["entities"] if node_id(ix["sha256"],n["type"],n["key"]) in g["nodes"]}
            for table in paper.get("tables",[]):
                try:
                    for problem in add_table(g,ix,pid,locals_[pid],table):errors.append(dict(paper=pid,kind="table",**problem))
                except (ValueError,KeyError,TypeError) as exc:errors.append(dict(paper=pid,kind="table",reason=str(exc)))
            pending.extend((pid,a) for a in paper.get("align",[]));errors.extend(dict(paper=pid,**v) for v in issues)
            queue.extend(dict(paper=pid,**v) for v in hints)
        except (OSError,ValueError,KeyError,TypeError,RuntimeError) as e:errors.append(dict(paper=pid,kind="input",reason=str(e)))
    for decision in job.get("separate",[]):
        try:
            left,right=(locals_[pid][key] for pid,key in (decision["left"],decision["right"]))
            keep_separate(g,left,right,decision["reason"])
        except (ValueError,KeyError,TypeError) as exc:errors.append(dict(kind="identity",input=decision,reason=str(exc)))
    for pid,a in pending:
        try:
            other,local=a["with"]
            proposal=dict(local=a["local"],existing=locals_[other][local],shared=a["shared"],reason=a["reason"])
            align(g,locals_[pid],[proposal],lambda k,i,r:errors.append(dict(paper=pid,kind=k,input=i,reason=str(r))))
        except (KeyError,TypeError,ValueError) as e:errors.append(dict(paper=pid,kind="identity",input=a,reason=str(e)))
    g["review"].extend(errors);g["conflicts"]=conflicts(g)
    write(out/"identity-decisions.json",dict(merged=g["alignments"],separate=g.get("separate",[]),
          unresolved=[r for r in g["review"] if r.get("kind")=="identity"]))
    groups,membership=canonical(g)
    g["status"]="partial" if g["review"] or g["conflicts"] or not g["edges"] or any(d["issues"] for d in g["documents"].values()) else "success"
    write(out/"graph.json",g);write(out/"entities.json",groups);export(g,out/"graph.graphml")
    write(out/"review-queue.json",queue)
    answers=[]
    for q in job.get("queries",[]):
        try:
            answer=ask(g,q,membership)
        except (TypeError,KeyError,ValueError) as e:answer=dict(status="cannot_determine",reason=str(e))
        edges=answer.get("edges",[])
        if edges:
            answer["facts"]=[dict(source_id=g["documents"][e["document"]].get("source_id"),predicate_phrase=e.get("predicate_phrase"),subject=g["nodes"][e["source"]]["label"],relation=e["type"],object=g["nodes"][e["target"]]["label"],condition=e["condition"],basis=e["basis"],file=g["documents"][e["document"]]["file"],evidence=e["evidence"]) for e in edges]
        if answer["status"] in ("no_supported_relation","no_supported_path"):
            answer["boundary"]="No supported result was found with these source, endpoint, direction and attribution filters."
            answer["examined_sources"]=[{"file":d["file"],"source_id":d.get("source_id"),"pages":d.get("scope_pages","all")} for d in g["documents"].values()]
        answers.append(dict(question=q,result=answer))
    compact=[]
    for row in answers:
        result=row["result"]
        edges=result.get("edges",[])+[edge for path in result.get("paths",[]) for edge in path]
        evidence=[dict(subject=g["nodes"][edge["source"]]["label"],
                       predicate=edge.get("predicate_phrase") or edge["type"],
                       object=g["nodes"][edge["target"]]["label"],
                       condition=edge["condition"],basis=edge["basis"],
                       **{k:ev[k] for k in ("source_id","paragraph_id","source_path","page","quote","anchor","start","end") if k in ev})
                  for edge in edges for ev in edge["evidence"]]
        compact.append(dict(question=row["question"].get("question",row["question"]),status=result["status"],
                            claims=evidence,observations=result.get("observations",[]),
                            difference=result.get("difference"),unit=result.get("unit"),
                            scope=result.get("examined_sources",[]),reason=result.get("reason") or result.get("boundary")))
    write(out/"compact-answers.json",compact)
    write(out/"queries.json",answers)
    (out/"answers.md").write_text(render(answers,g),encoding="utf-8")
    if any(a["result"]["status"] in ("cannot_determine","partial_search") for a in answers):
        g["status"]="partial";write(out/"graph.json",g)
    summary=dict(status=g["status"],inputs={pid:ix["sha256"] for pid,ix in indexes.items()},source_nodes=len(g["nodes"]),
                 canonical_entities=len(groups),relations=len(g["edges"]),review=g["review"],query_statuses=[a["result"]["status"] for a in answers])
    write(out/"run.json",summary);return summary
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("manifest",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args();print(json.dumps(run(a.manifest,a.out),ensure_ascii=False))
