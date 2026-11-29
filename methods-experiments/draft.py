"""Compile editable prose and keep unresolved settings in the review ledger."""
import argparse
import csv
import difflib
import json
import re
from pathlib import Path
from ledger import collect

TOKEN=re.compile(r"\{\{([\w.-]+)\}\}")
def render(sentence,ledger):
    template=sentence["text"]
    keys=list(dict.fromkeys(TOKEN.findall(template)+sentence.get("supports",[])))
    if not keys:raise ValueError("Sentence needs a source binding")
    literal=TOKEN.sub("",template)
    if re.search(r"(?<![\w])[-+]?\d+(?:[.,]\d+)?",literal):
        raise ValueError("Bind numeric literals through evidence placeholders")
    allowed={tuple(scope) for scope in sentence["scopes"]}
    for key in keys:
        f=ledger[key]
        if f["value"] is None:raise ValueError("Unresolved fact: "+key)
        if (f["run"],f["phase"]) not in allowed:raise ValueError("Sentence scope mismatch: "+key)
    if len(allowed)>1 and not sentence.get("comparison_basis"):
        raise ValueError("Cross-condition sentence needs a comparison basis")
    return TOKEN.sub(lambda m:ledger[m[1]]["value"],template),keys

def compile_plan(plan,root,out):
    ledger,issues=collect(root,plan["sources"],plan["facts"])
    issues.extend(dict(reason="author confirmation",question=q) for q in plan.get("questions",[]))
    sections=[];records=[]
    for section in plan["sections"]:
        paragraphs=[]
        for paragraph in section["paragraphs"]:
            sentences=[]
            for sentence in paragraph:
                try:
                    text,keys=render(sentence,ledger)
                    sentences.append(text)
                    records.append(dict(section=section["title"],text=text,facts=keys,scopes=sentence["scopes"],comparison_basis=sentence.get("comparison_basis")))
                except (ValueError,KeyError) as exc:
                    issues.append(dict(section=section["title"],template=sentence["text"],reason=str(exc)))
            if sentences:paragraphs.append(plan.get("joiner"," ").join(sentences))
        if paragraphs:sections.append("## "+section["title"]+"\n\n"+"\n\n".join(paragraphs))
    text="\n\n".join(sections)+"\n"
    (out/"methods.md").write_text(text,encoding="utf-8")
    audit=dict(case_id=plan["case_id"],status="partial" if issues else "success",facts=ledger,sentences=records,issues=issues)
    (out/"audit.json").write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding="utf-8")
    with (out/"parameters.csv").open("w",encoding="utf-8",newline="") as file:
        writer=csv.writer(file)
        writer.writerow(["id","run","phase","parameter","value","unit","object","source","locator","observed","source_kind"])
        for key,fact in ledger.items():
            for obs in fact["observations"] or [{}]:
                writer.writerow([key,fact["run"],fact["phase"],fact["name"],fact["value"],fact.get("unit",""),fact.get("object",""),obs.get("file",""),json.dumps(obs.get("locator",{}),ensure_ascii=False),obs.get("value",""),obs.get("kind","")])
    return audit

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("plan",type=Path);p.add_argument("out",type=Path);p.add_argument("--previous",type=Path)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    report=compile_plan(json.loads(a.plan.read_bytes()),a.plan.parent,a.out)
    if a.previous:
        new=(a.out/"methods.md").read_text().splitlines(True)
        diff=difflib.unified_diff(a.previous.read_text().splitlines(True),new,"previous","current")
        (a.out/"changes.diff").write_text("".join(diff),encoding="utf-8")
    print(report["status"],len(report["issues"]),"review items")
