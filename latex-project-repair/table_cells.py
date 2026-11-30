"""Locate editable table-cell spans while preserving the publisher's layout."""
import csv
import io
import re
from author import literal

BEGIN = re.compile(r"\\begin\{(tabular\*?|tabularx)\}\s*(?:\[[^\]]*\]\s*)?")
RULE = re.compile(r"\\(?:toprule|midrule|bottomrule|addlinespace|hline)\b(?:\s*\[[^\]]*\])?")
NUMBER = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?")
WRAP = re.compile(r"\\(textbf|emph|textit|mathrm|num)\{([^{}]+)\}|\$([^$]+)\$")
def group_end(s,pos):
    while pos<len(s) and s[pos].isspace():pos+=1
    if pos>=len(s) or s[pos]!="{":raise ValueError("Expected braced table width or column specification")
    depth=0
    for i in range(pos,len(s)):
        if s[i]=="{" and (i==0 or s[i-1]!="\\"):depth+=1
        if s[i]=="}" and (i==0 or s[i-1]!="\\"):
            depth-=1
            if not depth:return i+1
    raise ValueError("Unbalanced column specification")
def positions(code,env):
    hits=list(BEGIN.finditer(code,env.start(2),env.end(2)))
    if len(hits)!=1:raise ValueError("Expected one unnested table grid")
    m=hits[0];start=group_end(code,m.end())
    if m[1]!="tabular":start=group_end(code,start)
    end=code.find(r"\end{"+m[1]+"}",start,env.end(2))
    if end<0:raise ValueError("Tabular end missing")
    s=code[start:end]
    if re.search(r"\\(?:multirow|multicolumn|cmidrule|cline|begin)\b",s):
        raise ValueError("Merged cells, nested grids or partial rules require explicit review")
    grid=[];row_start=0
    for sep in [*re.finditer(r"\\\\(?:\[[^\]]*\])?",s),None]:
        stop=sep.start() if sep else len(s);row=s[row_start:stop]
        stripped=re.sub(r"^\s*(?:(?:"+RULE.pattern+r")\s*)*","",row)
        offset=start+row_start+len(row)-len(stripped)
        if stripped.strip():
            cells=[];col=0
            for amp in [*re.finditer(r"(?<!\\)&",stripped),None]:
                limit=amp.start() if amp else len(stripped)
                piece=stripped[col:limit];v=piece.strip();at=offset+col+len(piece)-len(piece.lstrip())
                if not v:raise ValueError("Empty grid cell")
                cells.append((v,at,at+len(v)))
                col=limit+1
            grid.append(cells)
        row_start=sep.end() if sep else len(s)
    return grid

def bound_cells(raw,code,env,source,label):
    grid=positions(code,env);rows=list(csv.reader(io.StringIO(source,newline=""),strict=True))
    if not rows or not rows[0] or not grid:raise ValueError("Empty table or CSV")
    width=len(rows[0])
    if any(len(r)!=width for r in rows+grid):raise ValueError("Ragged table")
    header=[c[0] for c in grid[0]];expected=[literal(c) for c in rows[0]]
    if len(set(header))!=width or len(set(expected))!=width:raise ValueError("Nonunique column identity")
    if set(expected)!=set(header):raise ValueError("Column names differ")
    keycol=header.index(expected[0]);texrows={r[keycol][0]:r for r in grid[1:]}
    keys=[literal(r[0]) for r in rows[1:]]
    if len(texrows)!=len(grid)-1 or len(keys)!=len(set(keys)):raise ValueError("Nonunique row identity")
    if set(texrows)!=set(keys):raise ValueError("Row names differ")
    changes=[]
    for ri,row in enumerate(rows[1:],2):
        for ci,want in enumerate(row[1:],1):
            value,a,b=texrows[literal(row[0])][header.index(expected[ci])]
            if raw[a:b]!=value:raise ValueError("Cell contains masked source constructs")
            wrapped=WRAP.fullmatch(value)
            if wrapped:
                k=2 if wrapped[2] is not None else 3
                if not NUMBER.fullmatch(wrapped[k]) or not NUMBER.fullmatch(want):raise ValueError("Only literal numeric interiors can be updated in styled cells")
                a,b=a+wrapped.start(k),a+wrapped.end(k)
            elif re.search(r"\\[A-Za-z]+|[{}$%]",value) and value!=literal(want):
                raise ValueError("Complex cell needs editorial review")
            changes.append((a,b,literal(want),f"{label} / {row[0]} / {rows[0][ci]} / CSV row {ri}"))
    return changes
