"""Audit and optionally repair elementary LaTeX bindings against named source material."""
import csv
import hashlib
import io
import json
import re
from pathlib import Path
from author import literal

COMMENT = re.compile(r"(?m)(?<!\\)%[^\n]*")
LABEL = re.compile(r"\\label\s*\{([^{}]+)\}")
ENV = re.compile(r"\\begin\{(equation\*?|align\*?|table\*?|figure\*?)\}([\s\S]*?)\\end\{\1\}")
TAB = re.compile(r"\\begin\{tabular\}(?:\[[^\]]+\])?\{[lcr| ]+\}([\s\S]*?)\\end\{tabular\}")
def masked(s):
    def blank(m):
        return re.sub(r"[^\n]", " ", m[0])
    literal_blocks=r"\\begin\{(verbatim\*?|lstlisting|minted)\}[\s\S]*?\\end\{\1\}|\\verb\*?([^a-zA-Z\s]).*?\2"
    return COMMENT.sub(blank,re.sub(literal_blocks,blank,s))
def unique(matches,message):
    hits=list(matches)
    if len(hits)!=1: raise ValueError(message+" (matches: "+str(len(hits))+")")
    return hits[0]
def within(root,name):
    path=(root/name).resolve()
    if root.resolve() not in path.parents: raise ValueError("Path outside declared input directory")
    return path
def pick(envs,label,kinds):
    return unique((m for m in envs if m[1].rstrip("*") in kinds and label in LABEL.findall(m[2])), "Ambiguous or absent labeled environment "+label)
def cells(s,base):
    grid=[]
    for row in re.finditer(r"(.*?)(?:(?<!\\)\\\\(?:\[[^\]]+\])?|$)",s,re.S):
        if not row[1].strip():continue
        group=[]
        for m in re.finditer(r"(.*?)(?:(?<!\\)&|$)",row[1],re.S):
            if m.start()==len(row[1]): break
            raw=m[1];value=raw.strip()
            if not value:raise ValueError("Empty or complex tabular cell")
            start=base+row.start(1)+m.start(1)+len(raw)-len(raw.lstrip())
            group.append((value,start,start+len(value)))
        grid.append(group)
    return grid

def inspect(root,contract):
    spec=json.loads(contract.read_bytes()); findings=[]; patches={}
    for i,item in enumerate(spec["checks"],1):
        base={"id":item.get("id",str(i)), "kind":item["kind"],"file":item["file"]}
        try:
            path=within(root,item["file"]); raw=path.read_text(); code=masked(raw)
            src=within(contract.parent,item["source"]); data=src.read_bytes(); text=data.decode("utf-8-sig")
            base.update(source=item["source"],source_sha256=hashlib.sha256(data).hexdigest())
            def compare(start,end,want,location):
                actual=raw[start:end]; ok=actual==want
                findings.append(dict(base,location=location,line=raw.count("\n",0,start)+1,start=start,end=end,
                                     actual=actual,expected=want,status="match" if ok else "mismatch"))
                if not ok:patches.setdefault(item["file"],[]).append((start,end,actual,want))
            envs=list(ENV.finditer(code));kind=item["kind"]
            if kind=="table":
                env=pick(envs,item["label"],{"table"})
                tab=unique(TAB.finditer(code,env.start(2),env.end(2)),"Expected one simple tabular")
                grid=cells(tab[1],tab.start(1));rows=list(csv.reader(io.StringIO(text,newline=""),strict=True))
                if not rows or not grid:raise ValueError("Empty table or CSV")
                header=[v[0] for v in grid[0]]
                if len(set(header))!=len(header) or len(set(rows[0]))!=len(rows[0]) or len(set(r[0] for r in rows[1:]))!=len(rows)-1:
                    raise ValueError("Nonunique table row/column identity")
                if header!=[literal(c) for c in rows[0]]:raise ValueError("Column names or order differ; review structure")
                seen=[r[0][0] for r in grid[1:] if r]
                if seen!=[literal(r[0]) for r in rows[1:] if r]:raise ValueError("Row names or order differ; review structure")
                if any(len(r)!=len(header) for r in rows+grid):raise ValueError("Ragged table")
                staged=[]
                for ri,(r,g) in enumerate(zip(rows[1:],grid[1:]),2):
                    for ci in range(1,len(r)):
                        _,start,end=g[ci]
                        if re.search(r"\\[A-Za-z]+|[{}$%]",raw[start:end]) and raw[start:end]!=literal(r[ci]):
                            raise ValueError("Formatted or commented cell requires editorial review")
                        staged.append((start,end,literal(r[ci]),f"{item['label']} / {r[0]} / {rows[0][ci]} / CSV row {ri}"))
                for position in staged:compare(*position)
            elif kind=="formula":
                env=pick(envs,item["label"],{"equation","align"})
                label=unique(LABEL.finditer(code,env.start(2),env.end(2)),"Expected single equation label")
                spans=[(env.start(2),label.start()),(label.end(),env.end(2))]
                start,end=unique(((a,b) for a,b in spans if code[a:b].strip()),"Formula spans multiple fragments")
                # Preserve comments, environment, label and surrounding whitespace.
                while start<end and raw[start].isspace():start+=1
                while end>start and raw[end-1].isspace():end-=1
                if "%" in raw[start:end] or not text.strip():raise ValueError("Unreviewed formula/comment structure")
                compare(start,end,text.strip(),item["label"]+" / source expression")
            elif kind=="reference":
                target=item["target"]
                if target not in text or not item["lead"].strip():raise ValueError("Missing target ID in supplied source note or empty phrase")
                pick(envs,target,{item["target_kind"]})
                m=unique(re.finditer(re.escape(item["lead"])+r"\\(?:eqref|ref|autoref|pageref)\s*\{([^{}]+)\}",code),"Ambiguous or absent prose-to-reference anchor")
                compare(m.start(1),m.end(1),target,item["lead"])
            else:raise ValueError("Unsupported binding kind "+kind)
        except (OSError,UnicodeError,ValueError,KeyError,IndexError,csv.Error) as exc:
            findings.append(dict(base,status="review",reason=str(exc)))
    return findings,patches

def apply(root,changes):
    staged={}
    for name,edits in changes.items():
        path=within(root,name);text=path.read_text();cursor=len(text)
        for a,b,prior,new in sorted(set(edits),reverse=True):
            if b>cursor or text[a:b]!=prior:raise ValueError("Overlapping or stale evidence-bound edit")
            text=text[:a]+new+text[b:];cursor=a
        staged[path]=text
    for path,text in staged.items():path.write_text(text)
