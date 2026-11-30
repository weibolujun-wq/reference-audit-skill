"""Replay a two-source collection with colliding local paragraph IDs; optionally verify publisher XML."""
import argparse,hashlib
from pathlib import Path
from audit_native import check as audit
from native import prepare,material,xml_paragraphs
from corpus import run,grounded
from kg import read,write

PAPERS=[
 ("alpha","10.1371/journal.pbio.1001745","Best Practices for Scientific Computing","best.xml","c6320f13fc4aecf1a59c2ec3a04a8205324a15a6eac24c4218ded1a1cb67479d",
  "The VCS also stores the entire history of those files","VCS","history","stores"),
 ("beta","10.1371/journal.pcbi.1005510","Good enough practices in scientific computing","good.xml","635792c6eb17476a610ada006615adf05a035c77049a49122e23397cb3e9b391",
  "Some data-cleaning tools, such as OpenRefine, provide a graphical user interface","OpenRefine","graphical user interface","provides")]
def verify(ok,label):
    if not ok:raise AssertionError(label)
    print("PASS",label)
def setup(out):
    out.mkdir(parents=True,exist_ok=False);sources=[];rows=[]
    for sid,doi,title,_,_,quote,sub,obj,rel in PAPERS:
        sources.append(dict(source_id=sid,doi=doi,title=title,license="CC BY",file="material.json"))
        rows.append(dict(source_id=sid,paragraph_id="p1",text=quote,section="Source excerpt"))
    write(out/"corpus-manifest.json",dict(sources=sources))
    write(out/"material.json",dict(doi=PAPERS[0][1],title=PAPERS[0][2],paragraphs=rows))
    return rows
def test(out,publisher=None):
    rows=setup(out)
    report=prepare(out/"corpus-manifest.json",out/"prep")
    verify(len(report)==2 and all("issue" not in r for r in report),"one aggregate partitions into two independently identified papers")
    from edgecheck import guard
    statement="Vessel A adsorbs substance B under vacuum."
    left,right=dict(label="Vessel A"),dict(label="substance B")
    edge=dict(type="source_relation",predicate_phrase="adsorbs",condition="under vacuum",rationale="Both endpoints and measurement condition occur in this clause.")
    guard(left,right,edge,[{"quote":statement}])
    for text,e in [(statement,dict(edge,condition="under pressure")),("Vessel A and substance B",dict(edge,predicate_phrase="and",condition=""))]:
        try:guard(left,right,e,[{"quote":text}])
        except ValueError:pass
        else:raise AssertionError("Unstated scope or mere conjunction admitted")
    verify(True,"source-worded predicate permits supported scope and rejects co-occurrence or an absent condition")
    from retrieve import retrieve,definitions
    hits=retrieve(out/"prep/job.json","VCS interface",3)
    verify([h["source_id"] for h in hits]==["alpha","beta"] and all(h["matched_paragraphs"]==1 for h in hits),"scoped retrieval includes evidence from both papers")
    defs=list(definitions("We compare support vector machine (SVM) and unrelated (XYZ)."))
    verify(len(defs)==1 and defs[0]["quote"]=="support vector machine (SVM)","definition candidate requires matching full form in the original")
    job=read(out/"prep/job.json")
    for p,(sid,doi,title,file,sha,q,sub,obj,rel) in zip(job["papers"],PAPERS):
        ix=read(out/"prep"/p["file"])
        verify(ix["metadata"]["doi"]==doi and ix["blocks"][0]["page"] is None,sid+" own DOI and paragraph-only coordinates")
        p["terms"]=[dict(key=k,label=n,type="concept") for k,n in (("s",sub),("o",obj))]
        p["relations"]=[{"from":"s","to":"o","type":rel,"evidence":[dict(source_id=sid,paragraph_id="p1",quote=q)]}]
        if publisher:
            path=publisher/file;raw=path.read_bytes()
            verify(hashlib.sha256(raw).hexdigest()==sha,"publisher snapshot "+sid)
            bs,meta,issues=xml_paragraphs(raw)
            verify(meta["doi"]==doi and any(q in b["text"] for b in bs),"verbatim excerpt present in actual JATS "+sid)
            verify(all(b["page"] is None for b in bs) and all(b["source_path"] for b in bs),"XML path fallback preserves absence of PDF page")
    job["queries"]=[dict(question="What does VCS store?",entity="VCS",relation="stores"),dict(question="Who provides the graphical interface?",entity="graphical user interface",relation="provides",direction="in"),dict(question="Does OpenRefine store history in these excerpts?",entity="OpenRefine",relation="stores",target="history")]
    write(out/"prep/job.json",job);r=run(out/"prep/job.json",out/"graph");g=read(out/"graph/graph.json")
    verify(r["query_statuses"]==["found","found","no_supported_relation"],"three executed queries include source-scoped unknown")
    for item in [*g["nodes"].values(),*g["edges"].values()]:
        assert item["paragraph_ids"]==["p1"]
        orig=next(v["text"] for v in rows if v["source_id"]==item["source_id"])
        for ev in item["evidence"]:
            assert ev["page"] is None and orig[ev["start"]:ev["end"]]==ev["quote"] and ev["source_id"]==item["source_id"]
    verify(len(g["nodes"])==4 and len(g["edges"])==2,"each node and edge resolves to the correct paper and original local paragraph")
    md=(out/"graph/answers.md").read_text()
    verify("alpha · p1" in md and "beta · p1" in md and "p.None" not in md,"readable evidence includes native locators")
    wrong=read(out/"prep/source-1.index.json")
    try:grounded(wrong,dict(source_id="beta",paragraph_id="p1",quote=PAPERS[0][5]))
    except ValueError:pass
    else:raise AssertionError("cross-assigned evidence accepted")
    verify(True,"same paragraph ID cannot authorize another paper's assertion")
    data=read(out/"material.json");data["source_id"]="alpha"
    del data["paragraphs"][1]["source_id"];write(out/"orphan.json",data)
    try:material(out/"orphan.json","alpha",aggregate=True)
    except ValueError:pass
    else:raise AssertionError("unassigned paragraph inherited aggregate root metadata")
    verify(True,"unassigned paragraph held when aggregate has a primary-paper root")
    alt=out/"standalone";alt.mkdir()
    write(alt/"corpus-manifest.json",read(out/"corpus-manifest.json"))
    write(alt/"material.json",data)
    for row,record in zip(rows,PAPERS):
        write(alt/(record[0]+"-material.json"),dict(doi=record[1],paragraphs=[dict(paragraph_id="p1",text=row["text"])]))
    inventory=prepare(alt/"corpus-manifest.json",alt/"prep")
    verify(all(r["file"]==r["source_id"]+"-material.json" for r in inventory),"ambiguous aggregate falls back only to independently identified paper inputs")
    xml="<article><body><sec><title>Units</title><p id='p1'>Measured x<sup>2</sup> here.</p></sec></body></article>"
    b=xml_paragraphs(xml.encode())[0][0]
    verify(b["paragraph_id"]=="p1" and b["text"]=="Measured x2 here." and b["page"] is None,"inline publisher text retains its actual paragraph ID")
    verify(audit(out,out/"graph")["checked"]["quotations"]==6,"independent audit reopens both source records and checks six slices")
    # Alias fixture: two different collected specimens share the same method name.
    for i,row in enumerate(data["paragraphs"]):
        row["source_id"]=PAPERS[i][0]
        row["text"]="  Calibration sample   from batch "+str(i+1)+" was recorded."
    controls=out/"controls";controls.mkdir()
    write(controls/"corpus-manifest.json",read(out/"corpus-manifest.json"))
    write(controls/"material.json",data)
    verify(audit(controls,out/"graph")["status"]=="review","stale graph or changed material detected")
    prepare(controls/"corpus-manifest.json",out/"separate-prep")
    j=read(out/"separate-prep/job.json")
    for p in j["papers"]:p["terms"]=[dict(key="x",label="Calibration sample",type="material")]
    j["separate"]=[dict(left=["paper1","x"],right=["paper2","x"],reason="The source explicitly assigns batch 1 and batch 2 to different specimens.")]
    j["papers"][1]["align"]=[dict(local="x",**{"with":["paper1","x"]},shared="Calibration sample",reason="Same spelling")]
    write(out/"separate-prep/job.json",j);run(out/"separate-prep/job.json",out/"separate")
    d=read(out/"separate/identity-decisions.json")
    verify(len(d["separate"])==1 and not d["merged"] and len(d["unresolved"])==1,"explicit nonidentity vetoes a proposed homonym merge")
    verify(audit(controls,out/"separate")["status"]=="pass","verbatim offsets preserved across indentation and repeated internal spaces")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("out",type=Path);p.add_argument("--publisher-dir",type=Path)
    a=p.parse_args();test(a.out,a.publisher_dir)
