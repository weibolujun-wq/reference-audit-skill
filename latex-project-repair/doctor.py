"""Compile, localize demonstrable defects, repair a copy and independently rebuild its ZIP."""
import argparse
import difflib
import hashlib
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import zipfile
from pathlib import Path,PurePosixPath
from build import run
from deliver import deliver
from project import prepare
from proofpage import previews
from bindings import masked

PACKAGES={"toprule":"booktabs","midrule":"booktabs","bottomrule":"booktabs","cmidrule":"booktabs","includegraphics":"graphicx","multirow":"multirow","mathbb":"amssymb","eqref":"amsmath","textcolor":"xcolor"}
ENVIRONMENTS={"align":"amsmath","align*":"amsmath","gather":"amsmath","split":"amsmath","tabularx":"tabularx","longtable":"longtable"}
CALL=re.compile(r"\\(input|include|includegraphics)(?:\s*\[[^\]]*\])?\s*\{([^{}]+)\}")
def save(path,x):path.write_text(json.dumps(x,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def unpack(src,out):
    out.mkdir(parents=True,exist_ok=False)
    with zipfile.ZipFile(src) as z:
        total=0;seen=set()
        for member in z.infolist():
            name=PurePosixPath(member.filename)
            if name.is_absolute() or ".." in name.parts or "\\" in member.filename or stat.S_ISLNK(member.external_attr>>16):
                raise ValueError("Unsupported archive path or symbolic link")
            if member.is_dir():continue
            total+=member.file_size
            if total>250_000_000 or len(seen)>=10000:raise ValueError("Archive exceeds documented project limit")
            if name in seen:raise ValueError("Duplicate archive member: "+str(name))
            seen.add(name);dest=out.joinpath(*name.parts);dest.parent.mkdir(parents=True,exist_ok=True)
            with z.open(member) as reader,dest.open("wb") as writer:shutil.copyfileobj(reader,writer)
def location(root,entry,log):
    for m in re.finditer(r"(?m)^([^\n]+?\.(?:tex|sty|cls)):(\d+):\s*(.+)$",log):
        file=(entry.parent/m[1]).resolve()
        if root.resolve() in file.parents and file.is_file():
            n=int(m[2]);lines=file.read_text(errors="replace").splitlines()
            if 1<=n<=len(lines):return file,n,lines[n-1],m[3]
    return None
def diagnose(root,entry,log):
    loc=location(root,entry,log)
    if not loc:return dict(reason="No unambiguous project file and line in compiler diagnostic")
    file,line,original,message=loc
    note=dict(file=str(file.relative_to(root)),line=line,source_line=original,message=message)
    active=masked(file.read_text()).splitlines()[line-1]
    missing=re.search(r"File [`']([^`'\n]+)' not found",log)
    if missing:
        name=Path(missing[1]);matches=list(CALL.finditer(active))
        literals=[m for m in matches if Path(m[2]).name.casefold() in {name.name.casefold(),name.stem.casefold()}]
        if len(literals)!=1:return dict(note,reason="Missing dependency; original literal cannot be identified uniquely",missing=str(name))
        call=literals[0];token=Path(call[2])
        if token.is_absolute() or ".." in token.parts or re.search(r"[\\#$]",call[2]):return dict(note,reason="Manual path resolution required")
        exts={".tex"} if call[1] in ("input","include") else {".pdf",".png",".jpg",".jpeg",".eps"}
        hits=[p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in exts and (p.name.casefold()==token.name.casefold() if token.suffix else p.stem.casefold()==token.name.casefold())]
        if len(hits)!=1:return dict(note,reason="Expected a single supplied file with matching name",candidates=[str(p.relative_to(root)) for p in hits])
        rel=os.path.relpath(hits[0],entry.parent)
        if call[1]=="include" and not token.suffix:rel=str(Path(rel).with_suffix(""))
        new=original[:call.start(2)]+rel+original[call.end(2):]
        if new==original:return dict(note,reason="Spelling already matches; inspect search paths")
        return dict(note,kind="resource_path",old=original,new=new,change_file=note["file"],change_line=line,
                    basis="Compiler named missing file; one matching local resource",resource_sha256=sha(hits[0]))
    pkg=None
    if "Undefined control sequence" in message:
        trailer=re.search(r"(?m)^l\."+str(line)+r"\s*(.*)$",log)
        cmd=re.search(r"\\([A-Za-z]+)\s*$",trailer[1]) if trailer else None
        if cmd and re.search(r"\\"+re.escape(cmd[1])+r"(?![A-Za-z])",active):pkg=PACKAGES.get(cmd[1])
    env=re.search(r"Environment ([\w*]+) undefined",message)
    if env:pkg=ENVIRONMENTS.get(env[1])
    if not pkg:return dict(note,reason="Manual correction needs document or author evidence")
    contents=entry.read_text();clean=masked(contents)
    start=list(re.finditer(r"(?m)^\s*\\begin\s*\{document\}",clean))
    if len(start)!=1:return dict(note,reason="No unique preamble insertion point")
    if re.search(r"\\(?:usepackage|RequirePackage)(?:\[[^\]]*\])?\{[^}]*\b"+pkg+r"\b",clean[:start[0].end()]):return dict(note,reason="Package declared already; verify template order and installed version")
    if not shutil.which("kpsewhich") or subprocess.run(["kpsewhich",pkg+".sty"],capture_output=True).returncode:return dict(note,reason="Required TeX dependency unavailable",package=pkg)
    n=clean.count("\n",0,clean.index(r"\begin",start[0].start()))+1
    old=contents.splitlines()[n-1]
    if not old.lstrip().startswith(r"\begin"):return dict(note,reason="Preamble marker shares a line with other source")
    return dict(note,kind="package",change_file=str(entry.relative_to(root)),change_line=n,old=old,
                new=r"\usepackage{"+pkg+"}\n"+old,basis="Observed undefined standard command/environment and installed provider",package=pkg)
def run_doctor(source,out,main=None,engine="auto",checks=None,limit=5,apply=True,preview_pages=(1,)):
    out=out.resolve();source=source.resolve()
    if out==source or source in out.parents:raise ValueError("Choose a fresh working directory outside source")
    out.mkdir(parents=True,exist_ok=False)
    try:
        if source.is_dir():original=source
        elif source.suffix.lower()==".zip":
            original=out/"supplied";unpack(source,original)
        else:raise ValueError("Supply a project directory or ZIP")
        tree=out/"edited";entry=prepare(original,tree,main);entry_name=str(entry.relative_to(tree))
    except (ValueError,OSError,zipfile.BadZipFile) as exc:
        record=dict(status="failed",input=source.name,stage="input",rounds=[],changes=[],limits=[str(exc)])
        save(out/"report.json",record)
        return record
    record=dict(status="partial",main=entry_name,rounds=[],changes=[],limits=[])
    before={}
    for turn in range(limit+1):
        part=out/f"round-{turn}";r=run(tree,part,entry_name,engine)
        record["rounds"].append(dict(build=f"{part.name}/build.json",status=r["status"],issues=r["issues"]))
        save(out/"report.json",record)
        if r["status"]!="failed":break
        bad=next((c for c in reversed(r["commands"]) if c["exit"]),None)
        if not bad:break
        text=(part/"logs"/bad["log"]).read_text(errors="replace")
        fix=diagnose(tree,entry,text)
        record["rounds"][-1]["diagnosis"]=fix
        if not apply or "kind" not in fix or turn==limit:break
        f=tree/fix["change_file"];old=f.read_text();lines=old.splitlines(keepends=True);i=fix["change_line"]-1
        if lines[i].rstrip("\r\n")!=fix["old"]:raise ValueError("Source location changed during repair")
        if fix in record["changes"]:break
        before.setdefault(f,old);lines[i]=fix["new"]+lines[i][len(fix["old"]):];f.write_text("".join(lines));record["changes"].append(fix)
    delta=[]
    for f,prior in before.items():delta.extend(difflib.unified_diff(prior.splitlines(True),f.read_text().splitlines(True),"original/"+str(f.relative_to(tree)),"edited/"+str(f.relative_to(tree))))
    (out/"changes.diff").write_text("".join(delta))
    delivery=deliver(tree,out/"delivery",entry_name,engine,checks);record["status"]=delivery["status"];record["delivery"]="delivery/delivery.json"
    if (out/"delivery/source.zip").is_file():record["editable"]="delivery/source.zip"
    if delivery.get("pdf"):
        pdf=out/"delivery"/delivery["pdf"];record["pdf"]="delivery/"+delivery["pdf"]
        pages=set(preview_pages)
        for check in delivery.get("visible_review",{}).get("checks",[]):
            pages.update(check.get("found_pages",[])[:1])
        record["visual_review"]=previews(pdf,out/"preview",pages)
        if record["visual_review"]["issues"]:record["limits"].extend(record["visual_review"]["issues"])
        unpack(out/record["editable"],out/"reopened")
        again=run(out/"reopened",out/"release-build",entry_name,engine)
        repdf=(out/"release-build/project"/entry_name).with_suffix(".pdf")
        record["rebuild_status"]=again["status"]
        if again["status"]=="failed" or not repdf.exists():
            record["status"]="partial";record["limits"].append("Archive rebuild failed")
        elif shutil.which("pdftotext"):
            def extract(f):return subprocess.check_output(["pdftotext","-layout",str(f),"-"])
            same=extract(pdf)==extract(repdf)
            record["rendered_text_equal"]=same
            if not same:record["status"]="partial";record["limits"].append("PDF text differed on rebuild")
        if again["status"]=="partial":record["status"]="partial"
    release_record=(out/"delivery/build/build.json")
    build=json.loads(release_record.read_bytes())
    commands=[shlex.join(row["argv"]) for row in build.get("commands",[])]
    environment=build.get("environment",{})
    version=next(iter(environment.get("version") or []),"unavailable")
    guide=["# Rebuilding the editable project","",
           "Extract delivery/source.zip into a fresh directory. Use the following working directory inside it.",
           "",str(Path(entry_name).parent),"","Engine observed in this run: "+version,"",
           "Commands executed, in order:","","```sh",*commands,"```","",
           "Build transcript and loaded dependencies: delivery/build/build.json",
           "Repair evidence and unresolved issues: report.json and changes.diff"]
    (out/"REBUILD.md").write_text("\n".join(guide)+"\n")
    record["release_summary"]=dict(pdf_delivered="pdf" in record,exact_repair_count=len(record["changes"]),
        zip_rebuild_verified=record.get("rebuild_status")=="success" and record.get("rendered_text_equal") is True)
    record["rebuild_guide"]="REBUILD.md"
    if "editable" in record:record["source_zip_sha256"]=sha(out/record["editable"])
    if "pdf" in record:record["pdf_sha256"]=sha(out/record["pdf"])
    save(out/"report.json",record);return record
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source",type=Path);p.add_argument("out",type=Path)
    p.add_argument("--main");p.add_argument("--engine",default="auto");p.add_argument("--checks",type=Path);p.add_argument("--diagnose-only",action="store_true")
    p.add_argument("--preview-page",action="append",type=int,help="Render a specific physical PDF page; can be repeated")
    a=p.parse_args()
    try:r=run_doctor(a.source,a.out,a.main,a.engine,a.checks,apply=not a.diagnose_only,preview_pages=a.preview_page or [1])
    except (ValueError,OSError,KeyError,zipfile.BadZipFile) as exc:p.exit(2,str(exc)+"\n")
    print(r["status"],len(r["changes"]));raise SystemExit(int(r["status"]!="success"))
