"""Prepare a clean editable working copy without stale auxiliary files."""
import re
import shutil
from pathlib import Path

AUX=(".aux",".toc",".out",".bcf",".blg",".fls",".fdb_latexmk",".synctex.gz",".run.xml",".log",".lof",".lot",".nav",".snm")
def prepare(source,dest,main=None):
    source=source.resolve()
    if source==dest.resolve() or source in dest.resolve().parents:
        raise ValueError("Choose an output directory outside the source project")
    for path in source.rglob("*"):
        if path.is_symlink():raise ValueError("Resolve linked project resources first: "+str(path))
    shutil.copytree(source,dest,ignore=shutil.ignore_patterns(".git","__pycache__",*["*"+x for x in AUX]))
    candidates=[]
    if main:
        entry=(dest/main).resolve()
        if dest.resolve() not in entry.parents or not entry.is_file():raise ValueError("Missing main file")
    else:
        for path in dest.rglob("*.tex"):
            text=re.sub(r"(?m)(?<!\\)%.*$","",path.read_text(errors="replace"))
            if re.search(r"\\documentclass\s*(?:\[|\{)",text):candidates.append(path)
        if len(candidates)!=1:raise ValueError("Specify --main; candidates: "+str(candidates))
        entry=candidates[0]
    entry.with_suffix(".pdf").unlink(missing_ok=True)
    return entry
