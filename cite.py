"""Offline anchored citation editor. All offsets are Unicode code points."""
import argparse
from markers import protected, overlaps
import difflib
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
STYLES = {"apa": "apa", "gb": "china-national-standard-gb-t-7714-2015-numeric"}
TYPES = {".bib": "biblatex", ".ris": "ris", ".xml": "endnotexml", ".json": "csljson"}
TOKEN = re.compile(r"\[(?:\d+(?:\s*[-–—]\s*\d+)?)(?:\s*[,，;；]\s*\d+(?:\s*[-–—]\s*\d+)?)*\]|\[(?:-?@[\w:.+/-]+)(?:\s*;\s*-?@[\w:.+/-]+)*\]")

def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

def load(path):
    return path.read_text(encoding="utf-8")

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def pandoc(args, data=None):
    result = subprocess.run(["pandoc", *args], input=data, capture_output=True, text=True)
    if result.returncode:
        raise ValueError(result.stderr.strip())
    return result.stdout

def library(path):
    if path.suffix.lower() == ".json":
        records = json.loads(load(path))
    else:
        fmt = TYPES.get(path.suffix.lower())
        if not fmt:
            raise ValueError("Unsupported library format: " + path.suffix)
        records = json.loads(pandoc(["-f", fmt, "-t", "csljson", str(path)]))
    if not isinstance(records, list) or not records:
        raise ValueError("Expected nonempty CSL record array")
    return records

def norm(value):
    value = unicodedata.normalize("NFKC", value)
    return re.sub(r"[\W_]+", "", value.casefold())

def canonicalize(records):
    by_id, aliases, groups, decisions, issues = {}, {}, {}, [], []
    for row in records:
        key = str(row.get("id", ""))
        if not key or key in by_id:
            raise ValueError("Missing or repeated library key: " + key)
        by_id[key] = dict(row)
        aliases[key] = key
        doi = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", str(row.get("DOI","")).strip(), flags=re.I).casefold()
        if not re.fullmatch(r"10\.\d{4,9}/\S+", doi):
            if doi:
                issues.append({"key":key,"reason":"malformed DOI"})
            continue
        groups.setdefault(doi, []).append(key)
    for doi, keys in groups.items():
        if len(keys) < 2:
            continue
        titles = {norm(str(by_id[k].get("title") or "")) for k in keys}
        if "" in titles or len(titles) != 1:
            issues.append({"keys":keys,"reason":"shared DOI with conflicting or absent titles"})
            continue
        # Explicit contradictory author identities, versions or bibliographic
        # coordinates keep the whole group separate pending inspection.
        def author_identity(record):
            names=record.get("author") or []
            return "|".join(norm(str(n.get("family") or n.get("literal") or "")) for n in names)
        conflict_fields=[]
        for field in ("author","type","version","volume","page"):
            values={author_identity(by_id[k]) if field=="author" else norm(str(by_id[k].get(field,""))) for k in keys}
            if len(values-{""})>1:
                conflict_fields.append(field)
        if conflict_fields:
            issues.append({"keys":keys,"reason":"shared DOI with conflicting identity fields","fields":conflict_fields})
            continue
        main = keys[0]
        for other in keys[1:]:
            aliases[other] = main
            copied, conflicts = [], []
            for field, value in by_id[other].items():
                if field in ("id","DOI","title") or not value:
                    continue
                if not by_id[main].get(field):
                    by_id[main][field] = value
                    copied.append(field)
                elif by_id[main][field] != value:
                    conflicts.append(field)
            decisions.append(dict(retained=main, merged=other, doi=doi, copied=copied, conflicts=conflicts))
            if conflicts:
                issues.append({"keys":[main,other],"reason":"metadata differences","fields":conflicts})
    titles = {}
    for k in by_id:
        if aliases[k] == k:
            titles.setdefault(norm(str(by_id[k].get("title",""))), []).append(k)
    for title, keys in titles.items():
        if title and len(keys) > 1:
            issues.append({"keys":keys,"reason":"same title; identity or version needs review"})
    return by_id, aliases, decisions, issues

def render(groups, rows, style, temp):
    # Assign internal citekeys independent of punctuation, unicode and database IDs.
    keys = list(dict.fromkeys(k for group in groups for k in group))
    ids = {k:f"item{n}" for n,k in enumerate(keys,1)}
    db = temp/"refs.json"
    dump(db,[dict(rows[k],id=ids[k]) for k in keys])
    source = "\n\n".join("["+"; ".join("@"+ids[k] for k in g)+"]" for g in groups)
    if style in STYLES:
        csl = temp / "style.csl"
        csl.write_bytes((HERE / "styles" / (STYLES[style] + ".txt")).read_bytes())
    else:
        csl = Path(style).resolve()
    doc = json.loads(pandoc(["-f","markdown","-t","json","--citeproc","--bibliography",str(db),"--csl",str(csl)],source))
    blocks = doc["blocks"]
    if len(blocks)!=len(groups)+1 or blocks[-1]["t"]!="Div":
        raise ValueError("Unexpected citeproc output shape")
    def markdown(blks):
        return pandoc(["-f","json","-t","markdown-raw_attribute-native_divs-native_spans-citations","--wrap=none"],
                      json.dumps(dict(doc,meta={},blocks=blks))).strip()
    # Strip Cite wrappers and retain the rich rendered spans, e.g. superscript.
    chunks=[]
    for b in blocks[:-1]:
        if b["t"]!="Para" or len(b["c"])!=1 or b["c"][0]["t"]!="Cite":
            raise ValueError("Missing rendered citation")
        chunks.append({"t":"Para","c":b["c"][0]["c"][1]})
    marks=markdown(chunks).split("\n\n")
    entries=blocks[-1]["c"][1]
    back={v:k for k,v in ids.items()}
    order=[back[x["c"][0][0].removeprefix("ref-")] for x in entries]
    if len(marks)!=len(groups) or set(order)!=set(keys):
        raise ValueError("Citation/bibliography cardinality mismatch")
    def flatten(item):
        if isinstance(item, list):
            out = []
            for child in item:
                if isinstance(child, dict) and child.get("t") in ("Span","Div"):
                    out.extend(flatten(child["c"][1]))
                else:
                    out.append(flatten(child))
            return out
        if isinstance(item, dict):
            return {k:flatten(v) for k,v in item.items()}
        return item
    return marks, markdown(flatten(entries)), order

def build(source, db, planpath, style):
    manuscript, plan = load(source), json.loads(load(planpath))
    if plan["source_sha256"]!=digest(source):
        raise ValueError("Stale plan: manuscript checksum changed")
    rows, aliases, merges, issues = canonicalize(library(db))
    if plan.get("library_sha256")!=digest(db):
        raise ValueError("Stale plan: library checksum changed")
    edits, groups, traces, seen = [], [], [], set()
    cursor=0
    for a in sorted(plan["anchors"],key=lambda a:a["start"]):
        start,end=a["start"],a["end"]
        if not (cursor<=start<=end<=len(manuscript)) or (start,end) in seen or manuscript[start:end]!=a["original"]:
            raise ValueError(f"Overlapping or stale anchor at {start}")
        seen.add((start,end))
        cursor=end
        evidence=[]
        keys=[]
        for link in a.get("links",[]):
            key=str(link["key"])
            if key not in rows:
                raise ValueError("Unknown key: "+key)
            support=link.get("support","unassessed")
            if support not in ("direct","partial","contradicts","unassessed"):
                raise ValueError("Unknown support verdict")
            if not a.get("claim") and support!="unassessed":
                raise ValueError("Provide the claim text for evidence evaluation")
            pstart=manuscript.rfind("\n\n",0,start)+2 if "\n\n" in manuscript[:start] else 0
            pend=manuscript.find("\n\n",end)
            if pend==-1: pend=len(manuscript)
            if a.get("claim") and a["claim"] not in manuscript[pstart:pend]:
                raise ValueError("Claim not found in citation paragraph")
            if support in ("direct","partial","contradicts"):
                claim = a["claim"].strip()
                if not (manuscript[pstart:start].rstrip().endswith(claim) or manuscript[end:pend].lstrip().startswith(claim)):
                    raise ValueError("Assessed claim must be adjacent to this citation")
                path=planpath.parent/link["source"]
                record=rows[key]
                trusted_ids={key,str(record.get("DOI","")),str(record.get("URL",""))}-{""}
                if link.get("source_id") not in trusted_ids:
                    raise ValueError("Evidence source_id must match cited key, DOI or URL")
                quote=link["quote"]
                source_text = load(path)
                if not quote.strip() or not link.get("location") or quote not in source_text:
                    raise ValueError(f"Evidence quote or locator invalid for {key}")
                if not link.get("source_id") or not link.get("basis"):
                    raise ValueError("Evidence needs a source identifier and claim-specific explanation")
                offset = link.get("quote_start")
                if offset is None and source_text.count(quote) == 1:
                    offset = source_text.index(quote)
                if offset is None:
                    issues.append(dict(start=start,key=key,reason="Repeated quotation; provide quote_start"))
                elif type(offset) is not int or offset < 0 or not source_text.startswith(quote,offset):
                    raise ValueError(f"Incorrect evidence offset for {key}")
                evidence.append(dict(link,source_sha256=digest(path),quote_start=offset,
                                     quote_end=offset+len(quote) if offset is not None else None))
            else:
                evidence.append(link)
            if support!="direct":
                issues.append(dict(start=start,key=key,reason=support))
            keys.append(aliases[key])
        keys=list(dict.fromkeys(keys))
        action=a.get("action","replace")
        if action not in ("replace","insert","delete","ignore","review"):
            raise ValueError("Unknown action")
        if not a.get("reason"):
            raise ValueError("Missing edit rationale")
        if action=="insert" and not manuscript[:start].rstrip().endswith(a.get("claim","").rstrip()):
            raise ValueError("Insert immediately after the exact supported claim, before sentence punctuation")
        if action=="insert" and (start!=end or not keys or any(e.get("support")!="direct" for e in evidence)):
            raise ValueError("Insertion requires zero-width anchor and direct evidence for each key")
        if action=="replace" and (not keys or start==end):
            raise ValueError("Replacement requires original citation and mapped keys")
        if action=="review" and a.get("review_label") and not re.fullmatch(r"\[[0-9\s,，;；–—-]+\]",a["original"]):
            raise ValueError("Inline unresolved labels require an original numeric marker")
        if action=="review":
            issues.append(dict(start=start,reason=a["reason"]))
        if action=="delete" and (not a["original"] or keys):
            raise ValueError("Deletion requires an old citation and no output keys")
        index=None
        if action in ("replace","insert"):
            index=len(groups)
            groups.append(keys)
        traces.append(dict(a,canonical_keys=keys,links=evidence,line=manuscript.count("\n",0,start)+1))
        edits.append((start,end,action,index))
    literals=protected(manuscript)
    unresolved=[m for m in TOKEN.finditer(manuscript) if not overlaps(*m.span(),literals) and not any(a<=m.start() and m.end()<=b for a,b in seen)]
    for m in unresolved:
        issues.append(dict(start=m.start(),original=m.group(),reason="unreviewed marker"))
    with tempfile.TemporaryDirectory() as folder:
        marks,bib,order=render(groups,rows,style,Path(folder)) if groups else ([], "", [])
    text=manuscript
    for trace,(a,b,action,i) in reversed(list(zip(traces,edits))):
        new=marks[i] if i is not None else "" if action=="delete" else manuscript[a:b]
        if action == "review" and trace.get("review_label"):
            new = "〔待核旧号 " + manuscript[a+1:b-1] + "〕"
        if style == "apa" and new.startswith("(") and a and manuscript[a-1].isascii() and manuscript[a-1].isalnum():
            new = " " + new
        trace["rendered"]=new
        text=text[:a]+new+text[b:]
    return text,bib,dict(status="partial" if issues else "success",inputs={str(p.name):digest(p) for p in [source,db,planpath]}, style=style,
        edits=traces,merges=merges,issues=issues,bibliography_order=order,uncited=[k for k in rows if aliases[k]==k and k not in order],
        metadata_scope="supplied library; external verification recorded separately")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("operation",choices=["inspect","build"])
    p.add_argument("source",type=Path); p.add_argument("library",type=Path)
    p.add_argument("out",type=Path); p.add_argument("--plan",type=Path)
    p.add_argument("--style",default="gb")
    args=p.parse_args()
    if args.out.exists():
        raise ValueError("Choose a fresh output directory")
    args.out.mkdir(parents=True)
    src=load(args.source)
    if args.operation=="inspect":
        records=library(args.library)
        dump(args.out/"library.json",records)
        literals=protected(src)
        anchors=[dict(start=m.start(),end=m.end(),original=m.group(),action="review",links=[],reason="candidate; inspect context") for m in TOKEN.finditer(src) if not overlaps(*m.span(),literals)]
        dump(args.out/"plan.json",dict(source_sha256=digest(args.source),library_sha256=digest(args.library),anchors=anchors))
        return
    if not args.plan:
        raise ValueError("--plan is required")
    body,bib,audit=build(args.source,args.library,args.plan,args.style)
    (args.out/"manuscript.md").write_text(body.rstrip()+"\n\n## References\n\n"+bib+"\n", encoding="utf-8")
    (args.out/"bibliography.md").write_text(bib+"\n",encoding="utf-8")
    dump(args.out/"audit.json",audit)
    (args.out/"changes.diff").write_text("".join(difflib.unified_diff(src.splitlines(True),body.splitlines(True),"original","edited")),encoding="utf-8")

if __name__=="__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as exc:
        sys.exit("citation workflow: "+str(exc))
