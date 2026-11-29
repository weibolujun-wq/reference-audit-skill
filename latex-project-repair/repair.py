"""Apply reviewed exact replacements to a fresh copy and retain a unified diff."""
import argparse
import difflib
import json
from pathlib import Path
from project import prepare

def repair(source,out,plan):
    out.mkdir(parents=True,exist_ok=False)
    root=(out/"project").resolve()
    prepare(source,root,plan.get("main"))
    changes=[]; originals={};working={}
    for edit in plan["edits"]:
        p=(root/edit["file"]).resolve()
        if root not in p.parents or p.suffix not in (".tex",".bib",".cls",".sty"):
            raise ValueError("Unsupported patch path")
        if not edit["basis"].strip() or not edit["old"]:raise ValueError("Missing basis or original snippet")
        if p not in working:originals[p]=working[p]=p.read_text(encoding="utf-8")
        if working[p].count(edit["old"])!=1:
            raise ValueError("Ambiguous or stale edit in "+str(p.relative_to(root)))
        working[p]=working[p].replace(edit["old"],edit["new"],1)
    for p,after in working.items():
        name=str(p.relative_to(root))
        changes.extend(difflib.unified_diff(originals[p].splitlines(True),after.splitlines(True),"a/"+name,"b/"+name))
        p.write_text(after,encoding="utf-8")
    (out/"changes.diff").write_text("".join(changes))
    (out/"decisions.json").write_text(json.dumps(plan,ensure_ascii=False,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source",type=Path);p.add_argument("plan",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args();repair(a.source,a.out,json.loads(a.plan.read_bytes()))
