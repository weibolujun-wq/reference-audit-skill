"""Deliver a template project and audit/repair verified source bindings in a fresh copy."""
import argparse
import difflib
import json
from pathlib import Path
from bindings import inspect,apply
from project import prepare
from deliver import deliver

def dump(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
def revise(source,contract,out,main=None,engine="auto",checks=None,fix=False):
    if out.resolve()==source.resolve() or source.resolve() in out.resolve().parents:raise ValueError("Choose a new output outside the original project")
    out.mkdir(parents=True,exist_ok=False)
    root=(out/"revised").resolve();entry=prepare(source,root,main)
    before,changes=inspect(root,contract);dump(out/"before.json",before)
    if fix: apply(root,changes)
    after,_=inspect(root,contract)
    diff=[]
    for name in sorted(changes):
        old=(source/name).read_text().splitlines(True);new=(root/name).read_text().splitlines(True)
        diff.extend(difflib.unified_diff(old,new,"original/"+name,"revised/"+name))
    (out/"changes.diff").write_text("".join(diff))
    result=deliver(root,out/"delivery",str(entry.relative_to(root)),engine,checks)
    if result.get("pdf"):
        fls=(out/"delivery/build/project"/entry.relative_to(root)).with_suffix(".fls")
        compiled_root=(out/"delivery/build/project").resolve()
        cwd=(compiled_root/entry.relative_to(root)).parent
        loaded={(cwd/l[6:]).resolve() for l in fls.read_text(errors="replace").splitlines() if l.startswith("INPUT ")} if fls.exists() else set()
        for name in sorted({a["file"] for a in after}):
            if (compiled_root/name).resolve() not in loaded:
                after.append(dict(file=name,status="review",reason="Checked source not loaded in final TeX run"))
    if result["status"]=="success" and (not after or any(a["status"]!="match" for a in after)):
        result["status"]="partial"
    result["audit"]={"initial":"before.json","final":"after.json","diff":"changes.diff","applied":bool(fix and changes)}
    dump(out/"after.json",after);dump(out/"result.json",result)
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("source","contract","out"):p.add_argument(n,type=Path)
    p.add_argument("--fix",action="store_true");p.add_argument("--main");p.add_argument("--checks",type=Path);p.add_argument("--engine",default="auto")
    a=p.parse_args();r=revise(a.source,a.contract,a.out,a.main,a.engine,a.checks,a.fix);print(r["status"]);raise SystemExit(int(r["status"]!="success"))
