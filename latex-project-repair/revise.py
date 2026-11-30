"""Deliver a template project and audit/repair verified source bindings in a fresh copy."""
import argparse
import difflib
import json
from pathlib import Path
from bindings import inspect,apply
from project import prepare
from deliver import deliver
from build import run

def dump(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
def loaded_sources(project,entry):
    root=project.resolve();main=root/entry;fls=main.with_suffix(".fls")
    if not fls.exists():return set()
    loaded=set()
    for line in fls.read_text(errors="replace").splitlines():
        if line.startswith("INPUT "):
            path=(main.parent/line[6:]).resolve()
            if root in path.parents:loaded.add(str(path.relative_to(root)))
    return loaded

def revise(source,contract,out,main=None,engine="auto",checks=None,fix=False):
    if out.resolve()==source.resolve() or source.resolve() in out.resolve().parents:raise ValueError("Choose a new output outside the original project")
    out.mkdir(parents=True,exist_ok=False)
    root=(out/"revised").resolve();entry=prepare(source,root,main)
    before,changes=inspect(root,contract)
    cross_file=[r for r in before if r.get("target_file",r["file"])!=r["file"] and r["status"]=="mismatch"]
    if fix and cross_file:
        original_build=out/"initial-build"
        initial=run(root,original_build,str(entry.relative_to(root)),engine)
        loaded=loaded_sources(original_build/"project",entry.relative_to(root))
        for r in cross_file:
            if initial["status"]=="failed" or not {r["file"],r["target_file"]}<=loaded:
                edit=(r["start"],r["end"],r["actual"],r["expected"])
                if edit in changes[r["file"]]:changes[r["file"]].remove(edit)
                r.update(status="review",reason="Original build did not establish that both reference source and target are loaded")
    dump(out/"before.json",before)
    if fix: apply(root,changes)
    after,_=inspect(root,contract)
    diff=[]
    for name in sorted(changes):
        old=(source/name).read_text().splitlines(True);new=(root/name).read_text().splitlines(True)
        diff.extend(difflib.unified_diff(old,new,"original/"+name,"revised/"+name))
    (out/"changes.diff").write_text("".join(diff))
    result=deliver(root,out/"delivery",str(entry.relative_to(root)),engine,checks)
    if result.get("pdf"):
        loaded=loaded_sources(out/"delivery/build/project",entry.relative_to(root))
        for name in sorted({a[k] for a in after for k in ("file","target_file") if k in a}):
            if name not in loaded:
                after.append(dict(file=name,status="review",reason="Checked source not loaded in final TeX run"))
    if result["status"]=="success" and (not after or any(a["status"]!="match" for a in after)):
        result["status"]="partial"
    result["audit"]={"initial":"before.json","final":"after.json","diff":"changes.diff","applied":bool(fix and any(changes.values()))}
    result["build_record"]="delivery/"+result["build_record"]
    if result.get("pdf"):result["pdf"]="delivery/"+result["pdf"]
    if (out/"delivery/source.zip").is_file():result["source_zip"]="delivery/source.zip"
    dump(out/"after.json",after);dump(out/"result.json",result)
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("source","contract","out"):p.add_argument(n,type=Path)
    p.add_argument("--fix",action="store_true");p.add_argument("--main");p.add_argument("--checks",type=Path);p.add_argument("--engine",default="auto")
    a=p.parse_args();r=revise(a.source,a.contract,a.out,a.main,a.engine,a.checks,a.fix);print(r["status"]);raise SystemExit(int(r["status"]!="success"))
