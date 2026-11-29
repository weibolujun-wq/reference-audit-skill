"""Anchor a manuscript to its local source snapshots and export clean prose."""
import argparse
import difflib
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from review import extra_checks
from matrix import export

def read(path):
    return path.read_text(encoding="utf-8")

def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")

def extract(path):
    ext=path.suffix.lower()
    if ext in (".md",".txt",".csv",".tsv",".json"):
        return read(path)
    if ext==".pdf":
        cmd=["pdftotext","-enc","UTF-8",str(path),"-"]
    elif ext in (".docx",".odt",".tex",".html"):
        cmd=["pandoc",str(path),"-t","plain","--wrap=none"]
    else:
        raise ValueError("Unsupported source: "+ext)
    return subprocess.run(cmd,capture_output=True,text=True,check=True,timeout=60).stdout

def index(manifest):
    spec=json.loads(read(manifest))
    sources={}
    for row in spec:
        key=row["id"]
        if key in sources or row["role"] not in ("prior","own"):
            raise ValueError("Duplicate ID or unrecognized role: "+key)
        path=manifest.parent/row["file"]
        record=dict(row,passages=[])
        try:
            content=path.read_bytes()
            record["sha256"]=hashlib.sha256(content).hexdigest()
            text=extract(path)
            for page,part in enumerate(text.split("\f"),1):
                for para,block in enumerate(re.split(r"\n\s*\n",part.strip()),1):
                    if block.strip():
                        record["passages"].append(dict(page=page if path.suffix.lower()==".pdf" else None,
                            paragraph=para,id=f"{key}:{page}:{para}",text=" ".join(block.split())))
            if row.get("expected_sha256") and row["expected_sha256"]!=record["sha256"]:
                record["passages"]=[]
                record["error"]="Snapshot changed; recheck all quotations and update manifest"
            elif not record["passages"]:
                record["error"]="No usable text; inspect scan or OCR against page image"
        except (OSError,ValueError,subprocess.SubprocessError) as exc:
            record["error"]=str(exc)
        sources[key]=record
    return sources

def compose(sources,plan,out):
    passages={p["id"]:(key,p) for key,s in sources.items() for p in s["passages"]}
    issues=[dict(source=k,reason=s["error"]) for k,s in sources.items() if "error" in s]
    issues.extend({"reason":str(x)} for x in plan.get("uncertainties",[]))
    evidence={}
    for item in plan["evidence"]:
        eid=item["id"]
        if eid in evidence:raise ValueError("Duplicate evidence ID "+eid)
        key,p=passages.get(item["passage"],(None,{}))
        quote=" ".join(item["quote"].split())
        if not key or not quote or quote not in p["text"]:
            issues.append(dict(evidence=eid,reason="Quotation missing from specified passage"))
            continue
        evidence[eid]=dict(item,source=key,page=p["page"],paragraph=p["paragraph"],offset=p["text"].index(quote))
    chunks=[];ledger=[];used=[];seen=set();covered=set()
    desired=set(plan.get("required_roles",["background","related","gap","contribution"]))
    for section in plan["sections"]:
        chunks.append("## "+section["title"]+"\n")
        for paragraph in section["paragraphs"]:
            lines=[]
            for claim in paragraph:
                cid=claim["id"]; role=claim["role"]; sentence=claim["text"].strip()
                if cid in seen: raise ValueError("Duplicate claim ID "+cid)
                seen.add(cid)
                problems=[]
                ids=claim.get("evidence",[])
                if not ids or any(e not in evidence for e in ids):problems.append("Missing verified excerpt")
                attached=[evidence[e] for e in ids if e in evidence]
                srcs=list(dict.fromkeys(e["source"] for e in attached))
                prior=[k for k in srcs if sources[k]["role"]=="prior"]
                own=[k for k in srcs if sources[k]["role"]=="own"]
                problems.extend(extra_checks(claim,attached,sources))
                if role=="contribution" and not own: problems.append("Contribution requires own material")
                if role=="related" and not prior:problems.append("Related work requires prior literature")
                if role=="gap" and (not prior or not claim.get("scope") or not claim.get("reason")):problems.append("Gap requires scoped inference and prior evidence")
                if not sentence or not claim.get("reason"):problems.append("Missing text or evidence rationale")
                if claim.get("outcome") and not any(e.get("kind")=="result" and sources[e["source"]]["role"]=="own" for e in attached):
                    problems.append("Outcome needs own result evidence")
                for k in prior:
                    if not all(sources[k].get(f) for f in ("author","year","title","venue")):
                        issues.append(dict(claim=cid,source=k,reason="Incomplete bibliography metadata"))
                if problems:
                    issues.append(dict(claim=cid,reason=problems))
                else:
                    covered.add(role)
                    for k in prior:
                        if k not in used:used.append(k)
                    style=plan.get("style","author-year")
                    if style=="numeric":mark="["+", ".join(str(used.index(k)+1) for k in prior)+"]"
                    elif style=="author-year":mark="("+"; ".join(f"{sources[k].get('author','?')}, {sources[k].get('year','?')}" for k in prior)+")"
                    else:raise ValueError("Choose numeric or author-year; apply requested journal CSL separately")
                    if prior:
                        punctuation=sentence[-1] if sentence[-1] in ".。!?！？" else ""
                        sentence=(sentence[:-1] if punctuation else sentence)+" "+mark+punctuation
                    lines.append(sentence)
                ledger.append(dict(claim,source_ids=srcs,rendered=sentence if not problems else None,issues=problems))
            if lines:chunks.append(plan.get("joiner"," ").join(lines)+"\n")
    for role in sorted(desired-covered):issues.append(dict(role=role,reason="No verified text for requested role"))
    refs=used if plan.get("style")=="numeric" else sorted(used,key=lambda k:(str(sources[k].get("author","")),str(sources[k].get("year",""))))
    if refs:
        chunks.append("## "+plan.get("bibliography_heading","References")+"\n")
        for n,k in enumerate(refs,1):
            s=sources[k];prefix=f"[{n}] " if plan.get("style")=="numeric" else ""
            chunks.append(prefix+f"{s.get('author','[author?]')} ({s.get('year','year?')}). {s.get('title','[title?]')}. {s.get('venue','[venue?]')}."+(" "+str(s['identifier']) if s.get('identifier') else "")+"\n")
    text="\n".join(chunks)
    (out/"manuscript.md").write_text(text,encoding="utf-8")
    report=dict(case_id=plan["case_id"],status="partial" if issues else "success",claims=ledger,evidence=list(evidence.values()),
        sources=[{k:v for k,v in s.items() if k!="passages"} for s in sources.values()],issues=issues,uncited_sources=sorted(set(sources)-{k for c in ledger if c['rendered'] for k in c['source_ids']}))
    save(out/"audit.json",report)
    export(report,out/"claim-source.csv")
    return report

def main():
    p=argparse.ArgumentParser();p.add_argument("manifest",type=Path);p.add_argument("output",type=Path);p.add_argument("--plan",type=Path);p.add_argument("--previous",type=Path)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
    sources=index(a.manifest);save(a.output/"passages.json",sources)
    if a.plan:
        report=compose(sources,json.loads(read(a.plan)),a.output)
        if a.previous:
            changes=difflib.unified_diff(read(a.previous).splitlines(True),read(a.output/"manuscript.md").splitlines(True),"previous","current")
            (a.output/"revision.diff").write_text("".join(changes),encoding="utf-8")
        print(report["status"],len(report["issues"]),"review items")
if __name__=="__main__":
    try:main()
    except (OSError,KeyError,ValueError,TypeError) as exc:sys.exit("compose: "+str(exc))
