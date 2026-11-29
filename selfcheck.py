"""Offline regression checks and optional replay on two pinned published manuscripts."""
import argparse
import copy
import csv
import json
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

from cite import HERE, canonicalize, digest, dump
from crosswalk import extract, identify
from manuscript import inventory, claim_context
from review import locate

def command(*args):
    return subprocess.run([sys.executable,"-B",str(HERE/"manuscript.py"),*map(str,args)],
                          capture_output=True,text=True)
def run(*args):
    result=command(*args)
    if result.returncode: raise RuntimeError(result.stderr)
def require(ok,label):
    if not ok: raise AssertionError(label)
    print("PASS",label)

def offline(tmp):
    ex=HERE/"example"; source=ex/"whole.md"; lib=ex/"three-records.json"
    rows=json.loads(lib.read_bytes()); text=source.read_text()
    for style in ("gb","apa"):
        out=tmp/style
        run(source,lib,out,"--style",style,"--decisions",ex/"whole-review.json","--office")
        final=(out/"manuscript.md").read_text()
        audit=json.loads((out/"audit.json").read_bytes()); edits=audit["edits"]
        xw=json.loads((out/"crosswalk.json").read_bytes())
        ledger=list(csv.DictReader((out/"claim-ledger.csv").read_text(encoding="utf-8-sig").splitlines()))
        require(len(xw["mapping"])==3 and all(text.startswith(r["original"],r["source_offset"]) for r in xw["decisions"]),style+" original bibliography identities and offsets")
        require(len(edits)==5 and len(ledger)==5 and len(audit["bibliography_order"])==3,style+" occurrence and bibliography counts")
        require(all(text.startswith(r["original"],int(r["source_offset"])) for r in ledger),style+" full-source ledger including appendix")
        require(final.count("## References")==1 and final.index("## Appendix")>final.index("## References"),style+" single bibliography in original position")
        require("`array[8]`" in final and "〔待核旧号 9〕" in final,style+" protected literal and visible uncertainty")
        require(edits[1]["links"][0]["support"]=="direct" and edits[1]["links"][0]["quote_start"]==0 and audit["status"]=="partial",style+" assertion-level verified quote")
        readback=(out/"docx-readback.txt").read_text()
        require("array[8]" in readback and "Appendix" in readback and "待核旧号 9" in readback,style+" DOCX reopened")
        require(edits[0]["rendered"]==edits[3]["rendered"] and (r"\[1\]" in edits[0]["rendered"] if style=="gb" else "Bowman" in edits[0]["rendered"]),style+" repeat citation and style")
    _,section=extract(text)
    bad=copy.deepcopy(section); bad["text"]=bad["text"].replace("D15-1075","N18-1202")
    mapping,_=identify(bad,rows);require("8" not in mapping,"DOI-title disagreement withheld")
    bad=copy.deepcopy(section);bad["text"]=bad["text"].replace("[2]","[8]")
    require("8" not in identify(bad,rows)[0],"duplicate old number withheld")
    no_doi=copy.deepcopy(section);no_doi["text"]=re.sub(r"https://doi.org/\S+","",no_doi["text"])
    require(len(identify(no_doi,rows)[0])==3,"title with author and year can recover absent DOI")
    duplicate=copy.deepcopy(rows[0]);duplicate["id"]="another-key"
    require(canonicalize([rows[0],duplicate])[1]["another-key"]==rows[0]["id"],"compatible duplicate merged")
    duplicate["author"][1]["family"]="Other"
    require(canonicalize([rows[0],duplicate])[1]["another-key"]=="another-key","conflicting coauthor withheld")
    body="---\ntitle: '[8]'\n---\n\n```\n[8]\n```\n\n$x[8]$ [8](url) [3–1] (Bowman et al., 2015) [@missing]"
    anchors=inventory(body,rows,{"8":rows[0]["id"]})
    require(len(anchors)==3 and next(a for a in anchors if a["original"]=="[3–1]")["review_label"],"metadata, code, math, links and malformed range")
    group=next(a for a in anchors if a["original"].startswith("("))
    require(group["action"]=="replace" and group["links"][0]["key"]=="bowman-etal-2015-large","unambiguous author-year identity")
    mixed=inventory("See [7–9].",rows,{"8":rows[0]["id"]})[0]
    require(mixed["action"]=="review" and mixed["missing_numbers"]==["7","9"] and set(mixed["resolved_candidates"])=={"8"},"mixed range retains identified part without inventing a numbering")
    run(source,lib,tmp/"evidence","--sources",ex/"sources.json")
    queue=json.loads((tmp/"evidence"/"evidence-candidates.json").read_bytes())
    candidate=queue["occurrences"][1]["candidates"][0]
    require(candidate["status"]=="candidate_only" and (ex/"multinli-excerpt.txt").read_text().startswith(candidate["quote"],candidate["quote_start"]),"offline passage search returns a replayable location")
    clone=copy.deepcopy(rows[0]);clone["id"]="other";clone["title"]="Another paper"
    require(inventory("(Bowman et al., 2015)",rows+[clone],{})[0]["action"]=="review","same author and year kept ambiguous")
    try:locate("Same [8]. Same [8].",dict(claim="Same",action="replace",original="[8]"))
    except ValueError:pass
    else:raise AssertionError("Repeated anchor must be disambiguated")
    require(locate("Same [8]. Same [8].",dict(claim="Same",action="replace",original="[8]",occurrence=2))["start"]==15,"repeated phrase requires explicit location")
    # A valid quote for the preceding sentence must not authorize editing a different sentence.
    review=json.loads((ex/"whole-review.json").read_bytes())
    body,_=extract(text); pos=body.index("[2]")
    review[0].update(original="[2]",start=pos,end=pos+3)
    review[0]["links"][0]["source"]=str(ex/"multinli-excerpt.txt")
    wrong=tmp/"wrong.json";dump(wrong,review)
    result=command(source,lib,tmp/"wrong","--decisions",wrong)
    require(result.returncode and "adjacent" in result.stderr,"reject real evidence on wrong claim in same paragraph")
    # The basic DOCX import uses printed numeric labels, not Zotero fields.
    doc=tmp/"input.docx"; subprocess.run(["pandoc",str(source),"-o",str(doc)],check=True)
    run(doc,lib,tmp/"import")
    require(len(json.loads((tmp/"import"/"audit.json").read_bytes())["bibliography_order"])==3,"full DOCX numeric round trip")

PAPERS=[
    ("umap","fff57f0f767352cd95eeac20436fd09cc6c11939","",2,2),
    ("hdbscan","c3c259ea7c849a53339a0bf8fb12bd1fb5a68cc0","paper/",5,4),
]
def publications(tmp):
    for project,rev,directory,points,records in PAPERS:
        dest=tmp/project;dest.mkdir()
        for name in ("paper.md","paper.bib"):
            url=f"https://raw.githubusercontent.com/lmcinnes/{project}/{rev}/{directory}{name}"
            with urllib.request.urlopen(url,timeout=15) as response: (dest/name).write_bytes(response.read())
        source=dest/"paper.md";run(source,dest/"paper.bib",dest/"result")
        audit=json.loads((dest/"result"/"audit.json").read_bytes())
        # Independent manual inventory + lightweight verification against the literal source occurrences.
        keys=re.findall(r"\[@([\w-]+)\]",source.read_text());edits=audit["edits"]
        require(len(edits)==points and [e["canonical_keys"] for e in edits]==[[k] for k in keys],project+" published source occurrence identity")
        require(audit["bibliography_order"]==list(dict.fromkeys(keys)) and len(audit["bibliography_order"])==records,project+" ordered cited records")
        require(all(claim_context(source.read_text(),e["start"]) for e in edits),project+" soft-wrapped citation contexts")
        require(all(e["links"][0]["support"]=="unassessed" for e in edits),project+" metadata-only scope")
        print(project,"source SHA-256",digest(source),"library",digest(dest/"paper.bib"))
if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--published",action="store_true",help="Also fetch and test two pinned JOSS manuscripts")
    with tempfile.TemporaryDirectory() as tmp:
        offline(Path(tmp))
        if ap.parse_args().published: publications(Path(tmp))
