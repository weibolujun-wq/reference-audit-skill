"""Audit and optionally repair elementary LaTeX bindings against named source material."""
import csv
import hashlib
import json
import re
from pathlib import Path
from table_cells import bound_cells

COMMENT = re.compile(r"(?m)(?<!\\)%[^\n]*")
LABEL = re.compile(r"\\label\s*\{([^{}]+)\}")
ENV = re.compile(r"\\begin\{(equation\*?|align\*?|table\*?|figure\*?)\}([\s\S]*?)\\end\{\1\}")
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
                for position in bound_cells(raw,code,env,text,item["label"]):compare(*position)
            elif kind=="formula":
                env=pick(envs,item["label"],{"equation","align"})
                a,b=env.span(2)
                if env[1].startswith("align"):
                    if r"\begin{" in code[a:b]:raise ValueError("Nested math alignment needs review")
                    delimiters=list(re.finditer(r"\\\\(?:\[[^\]]*\])?",code[a:b]))
                    starts=[a]+[a+m.end() for m in delimiters];ends=[a+m.start() for m in delimiters]+[b]
                    a,b=unique(((u,v) for u,v in zip(starts,ends) if item["label"] in LABEL.findall(code[u:v])),"Equation row not unique")
                    if len(re.findall(r"(?<!\\)&",code[a:b]))!=len(re.findall(r"(?<!\\)&",text)):
                        raise ValueError("Source formula changes alignment structure")
                label=unique(LABEL.finditer(code,a,b),"Expected single label in equation row")
                spans=[(a,label.start()),(label.end(),b)]
                start,end=unique(((a,b) for a,b in spans if code[a:b].strip()),"Formula spans multiple fragments")
                # Preserve comments, environment, label and surrounding whitespace.
                while start<end and raw[start].isspace():start+=1
                while end>start and raw[end-1].isspace():end-=1
                if "%" in raw[start:end] or not text.strip():raise ValueError("Unreviewed formula/comment structure")
                if re.search(r"\\(?:tag|notag|nonumber|intertext|label|begin|end)\b",raw[start:end]+" "+text) or (env[1].startswith("align") and r"\\" in text):
                    raise ValueError("Formula changes a numbering or structural command; review row manually")
                compare(start,end,text.strip(),item["label"]+" / source expression")
            elif kind=="reference":
                target=item["target"]
                if not re.search(r"(?<![\w:-])"+re.escape(target)+r"(?![\w:-])",text) or not item["lead"].strip():raise ValueError("Missing target ID in supplied source note or empty phrase")
                dest=item.get("target_file",item["file"])
                if dest!=item["file"]:
                    envs=list(ENV.finditer(masked(within(root,dest).read_text())))
                pick(envs,target,{item["target_kind"]})
                base["target_file"]=dest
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
