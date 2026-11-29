"""Build an editable citation-managed manuscript from an intact draft and its library."""
import argparse
import csv
import difflib
import json
import os
import zipfile
import re
import subprocess
import tempfile
import shutil
import sys
from pathlib import Path

from cite import TOKEN, build, digest, dump, library, load, norm, pandoc
from crosswalk import extract, identify
from markers import protected, overlaps
from numeric import apply
from review import locate
from sources import evidence_queue

YEAR_GROUP = re.compile(r"[(（]([^()（）\n]{2,180}?[,，]\s*(?:18|19|20)\d{2}[a-z]?[^()（）\n]{0,140})[)）]")
AUTHOR_YEAR = re.compile(r"([^,，;；]+)[,，]\s*((?:18|19|20)\d{2})([a-z]?)")
SIMPLE_KEYS = re.compile(r"\[@[\w:.+/-]+(?:\s*;\s*@[\w:.+/-]+)*\]")
def year_names(rows):
    index = {}
    for row in rows:
        authors = row.get("author") or []
        dates = (row.get("issued") or {}).get("date-parts") or [[]]
        if not authors or not dates[0]:
            continue
        names = [a.get("family") or a.get("literal") or "" for a in authors]
        if any(not n for n in names):
            continue
        if len(names) == 1:
            forms = [names[0]]
        elif len(names) == 2:
            forms = [" & ".join(names), " and ".join(names), "和".join(names)]
        else:
            forms = [names[0]+" et al.", names[0]+" 等"]
        for form in forms:
            index.setdefault((norm(form), str(dates[0][0])), set()).add(str(row["id"]))
    return index

def inventory(body, rows, mapping):
    spans = protected(body)
    anchors = []
    keys = {str(r["id"]) for r in rows}
    years = year_names(rows)
    for pattern in (TOKEN, YEAR_GROUP):
        for m in pattern.finditer(body):
            if overlaps(*m.span(), spans):
                continue
            a = dict(start=m.start(), end=m.end(), original=m[0], action="review",
                     links=[], reason="Citation candidate requires review")
            ids = []
            if SIMPLE_KEYS.fullmatch(m[0]):
                ids = [k.strip()[1:] for k in m[0][1:-1].split(";")]
                if not all(k in keys for k in ids): ids=[]
            elif pattern is YEAR_GROUP:
                for part in re.split("[;；]", m[1]):
                    pair = AUTHOR_YEAR.fullmatch(part.strip())
                    hits = years.get((norm(pair[1]), pair[2]), set()) if pair and not pair[3] else set()
                    if len(hits) != 1:
                        ids = []
                        break
                    ids.append(next(iter(hits)))
            if ids:
                a.update(action="replace", links=[dict(key=k, support="unassessed") for k in ids],
                         reason="Exact library key" if pattern is TOKEN else "Unique complete author-year form")
            spans.append(m.span())
            anchors.append(a)
    return apply({"anchors":anchors},mapping)["anchors"]

def normalize_input(path,out):
    if path.suffix.lower() in (".md", ".txt", ".markdown"):
        return load(path)
    if path.suffix.lower()==".docx":
        result=subprocess.run(["pandoc",str(path.resolve()),"-t","markdown","--wrap=none","--track-changes=accept","--extract-media=assets"],cwd=out,capture_output=True,text=True)
        if result.returncode: raise ValueError(result.stderr.strip())
        text=result.stdout
        # Pandoc escapes printed numeric brackets; canonicalize these outside literal blocks only.
        spans=protected(text)
        return re.sub(r"\\\[([0-9\s,，;；–—-]+)\\\]",lambda m:m[0] if overlaps(*m.span(),spans) else "["+m[1]+"]",text)
    raise ValueError("Expected UTF-8 Markdown/text or DOCX; convert other inputs with location records")

def decisions(path, anchors, body):
    by_span={(a["start"],a["end"]):a for a in anchors}
    used=set()
    for item in json.loads(path.read_bytes()):
        if "start" not in item and "end" not in item:
            item=locate(body,item)
        pos=(item["start"],item["end"])
        if pos in used: raise ValueError("Duplicate reviewed span "+str(pos))
        used.add(pos)
        for link in item.get("links",[]):
            if link.get("source"): link["source"]=str((path.parent/link["source"]).resolve())
        by_span[pos]=item
    return sorted(by_span.values(),key=lambda x:(x["start"],x["end"]))

def claim_context(body,pos):
    prefix=body[:pos]
    fragment=re.split(r"\n[ \t]*\n|[。！？]",prefix)[-1]
    return re.split(r"(?<=[.!?])\s+(?=[A-Z])",fragment)[-1].strip()

def ledger(path,body,audit,section):
    with path.open("w",newline="",encoding="utf-8-sig") as out:
        fields="line source_offset original rendered claim_or_context action key canonical_key support source_id location quote basis reason".split()
        writer=csv.DictWriter(out,fields); writer.writeheader()
        for a in audit["edits"]:
            offset=a["start"]
            if section and offset>=section["start"]: offset+=section["end"]-section["start"]
            for link in a["links"] or [{}]:
                row={k:link.get(k,"") for k in ("key","support","source_id","location","quote","basis")}
                row.update({k:a[k] for k in ("line","original","rendered","action","reason")})
                row.update(source_offset=offset,claim_or_context=a.get("claim") or claim_context(body,a["start"]),
                           canonical_key=audit["alias_map"].get(link.get("key"),""))
                writer.writerow(row)

def run(a):
    rows=library(a.library)
    out=a.out
    out.mkdir(parents=True,exist_ok=False)
    source=normalize_input(a.source,out)
    body,section=extract(source)
    mapping,identities=identify(section,rows)
    if a.mapping:
        override=json.loads(a.mapping.read_bytes()); ids={str(r["id"]) for r in rows}
        if not isinstance(override,dict) or any(not str(n).isdigit() or k not in ids for n,k in override.items()):
            raise ValueError("Reviewed mapping must map numeric strings to existing library keys")
        mapping.update(override)
    (out/"source.md").write_text(source,encoding="utf-8")
    draft=out/"body.md"; draft.write_text(body,encoding="utf-8")
    dump(out/"crosswalk.json",dict(mapping=mapping,decisions=identities,section=section,overrides=override if a.mapping else {}))
    anchors=inventory(body,rows,mapping)
    if a.decisions: anchors=decisions(a.decisions,anchors,body)
    plan=out/"plan.json"
    dump(plan,dict(source_sha256=digest(draft),library_sha256=digest(a.library),anchors=anchors))
    revised,bib,audit=build(draft,a.library,plan,a.style)
    if section:
        pos=section["start"]+sum(len(e["rendered"])-len(e["original"]) for e in audit["edits"] if e["start"]<section["start"])
        heading=section["heading"]
    else:
        pos=len(revised); heading="## References"
    if bib:
        assembled=revised[:pos].rstrip()+"\n\n"+heading+"\n\n"+bib+"\n\n"+revised[pos:].lstrip("\n")
    elif section:
        assembled=revised[:pos]+source[section["start"]:section["end"]]+revised[pos:]
    else: assembled=revised
    final=assembled.rstrip()+"\n"
    (out/"manuscript.md").write_text(final,encoding="utf-8")
    (out/"bibliography.md").write_text(bib+"\n",encoding="utf-8")
    audit["alias_map"]={str(r["id"]):str(r["id"]) for r in rows}
    audit["alias_map"].update({m["merged"]:m["retained"] for m in audit["merges"]})
    audit["issues"].extend(r for r in identities if "reason" in r)
    if a.source.suffix.lower()==".docx":
        with zipfile.ZipFile(a.source) as archive:
            xml=archive.read("word/document.xml")
            if any(tag in xml for tag in (b"<w:instrText",b"<w:fldSimple",b"<w:fldChar",b"<w:ins ",b"<w:del ")):
                audit["issues"].append({"reason":"Word fields or revisions detected; normalized work copy requires native-document comparison"})
    if not audit["bibliography_order"]: audit["issues"].append({"reason":"No resolved citations; inspect unnumbered, narrative, footnote or missing records"})
    unresolved_refs=[r for r in identities if "reason" in r and r.get("original")]
    if unresolved_refs:
        (out/"unmatched-references.md").write_text("\n\n".join(r["original"] for r in unresolved_refs)+"\n",encoding="utf-8")
    if a.sources:
        occurrences=[(e,e.get("claim") or claim_context(body,e["start"])) for e in audit["edits"]]
        queue=evidence_queue(a.sources,occurrences,audit["alias_map"])
        dump(out/"evidence-candidates.json",queue)
        audit["issues"].extend(queue["source_errors"])
    audit["status"]="partial" if audit["issues"] else "success"
    audit["input_file"]={"name":a.source.name,"sha256":digest(a.source),"offset_basis":"source.md (Unicode code points)"}
    audit["library_file"]={"name":a.library.name,"sha256":digest(a.library)}
    audit["scope"]="Detected and reviewed anchors; inspect the draft for unmarked claims and unsupported citation forms."
    dump(out/"audit.json",audit)
    ledger(out/"claim-ledger.csv",body,audit,section)
    (out/"changes.diff").write_text("".join(difflib.unified_diff(source.splitlines(True),final.splitlines(True),"source.md","manuscript.md")),encoding="utf-8")
    if a.office or a.preview:
        doc=out/"manuscript.docx"
        resources=os.pathsep.join([str(out.resolve()),str(a.source.resolve().parent)])
        conversion=subprocess.run(["pandoc","--resource-path",resources,str(out/"manuscript.md"),"-o",str(doc)],capture_output=True,text=True)
        if conversion.returncode:raise ValueError(conversion.stderr.strip())
        if conversion.stderr.strip():
            audit["issues"].append({"reason":"Word conversion diagnostic","detail":conversion.stderr.strip()})
            audit["status"]="partial";dump(out/"audit.json",audit)
        (out/"docx-readback.txt").write_text(pandoc([str(doc),"-t","plain","--wrap=none"]),encoding="utf-8")
    if a.preview:
        client=shutil.which("soffice") or shutil.which("libreoffice")
        if client:
            try:
                with tempfile.TemporaryDirectory() as profile:
                    result=subprocess.run([client,"-env:UserInstallation="+Path(profile).as_uri(),"--headless","--convert-to","pdf","--outdir",str(out.resolve()),str(doc.resolve())],capture_output=True,text=True,timeout=90)
                    if result.returncode or not (out/"manuscript.pdf").is_file():
                        raise ValueError(result.stderr.strip() or "Converter produced no PDF")
                if not (out/"manuscript.pdf").read_bytes().startswith(b"%PDF-"):
                    raise ValueError("Invalid preview header")
                audit["preview"]="manuscript.pdf"
            except (ValueError,OSError,subprocess.TimeoutExpired) as exc:
                audit["issues"].append({"reason":"Preview conversion: "+str(exc)})
                audit["status"]="partial"
        else:
            audit["issues"].append({"reason":"PDF preview requires LibreOffice"})
            audit["status"]="partial"
        dump(out/"audit.json",audit)
    print(json.dumps(dict(status=audit["status"],occurrences=len(anchors),bibliography=len(audit["bibliography_order"]),issues=len(audit["issues"])),ensure_ascii=False))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("source","library","out"): p.add_argument(name,type=Path)
    p.add_argument("--style",default="gb"); p.add_argument("--mapping",type=Path)
    p.add_argument("--decisions",type=Path); p.add_argument("--office",action="store_true")
    p.add_argument("--sources",type=Path,help="Local cited-source manifest, keyed by original library ID")
    p.add_argument("--preview",action="store_true",help="Render DOCX and export a PDF preview via LibreOffice")
    try: run(p.parse_args())
    except (ValueError,KeyError,TypeError,OSError,subprocess.CalledProcessError) as exc:
        sys.exit("manuscript workflow: "+str(exc))
