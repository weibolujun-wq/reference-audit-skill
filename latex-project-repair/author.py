"""Insert source-backed prose and tables at unique markers in a supplied template."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from repair import repair

ESCAPE={"\\":r"\textbackslash{}","~":r"\textasciitilde{}","^":r"\textasciicircum{}"}
ESCAPE.update({c:"\\"+c for c in "#$%&_{}"})

def literal(value):
    return "".join(ESCAPE.get(c,c) for c in value)

def compile_edits(materials,spec):
    edits=[];sources=[]
    for block in spec["blocks"]:
        path=materials/block["source"]
        raw=path.read_bytes()
        text=raw.decode("utf-8-sig")
        anchor={"file":block["source"],"sha256":hashlib.sha256(raw).hexdigest()}
        kind=block["kind"]
        if kind=="table":
            rows=list(csv.reader(io.StringIO(text,newline=""),strict=True))
            cols=len(rows[0]) if rows else 0
            if not cols or any(len(row)!=cols for row in rows):raise ValueError("Ragged or empty CSV")
            lines=[" & ".join(literal(cell) for cell in row)+r" \\" for row in rows]
            tabular=r"\begin{tabular}{"+"l"*cols+"}"
            fragment="\n".join([tabular,*lines,r"\end{tabular}"])
            anchor.update(rows_including_header=len(rows),columns=cols)
        elif kind in ("prose","formula"):
            lines=text.splitlines()
            first,last=block["lines"]
            if not 1<=first<=last<=len(lines):raise ValueError("Excerpt outside source")
            excerpt="\n".join(lines[first-1:last])
            if not excerpt.strip():raise ValueError("Empty excerpt")
            fragment=literal(excerpt) if kind=="prose" else excerpt
            anchor["lines"]=[first,last]
        else:raise ValueError("Unknown material kind: "+kind)
        marker=block["marker"]
        if not marker.strip():raise ValueError("Specify a unique insertion marker")
        edits.append(dict(file=block["target"],old=marker,new=fragment,basis=block["basis"]))
        sources.append(dict(anchor,target=block["target"],marker=marker,kind=kind,basis=block["basis"]))
    return {"main":spec.get("main"),"edits":edits},sources

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("template","materials","plan","out"):p.add_argument(name,type=Path)
    a=p.parse_args()
    edits,sources=compile_edits(a.materials,json.loads(a.plan.read_bytes()))
    repair(a.template,a.out,edits)
    (a.out/"source-map.json").write_text(json.dumps(sources,ensure_ascii=False,indent=2))
