"""Record the actual engine and loaded template, package and font files."""
import hashlib
import os
import subprocess
from pathlib import Path

def environment(entry,engine):
    names={}
    fls=entry.with_suffix(".fls")
    if fls.is_file():
        for line in fls.read_text(errors="replace").splitlines():
            if not line.startswith("INPUT "):continue
            p=(entry.parent/line[6:]).resolve()
            if p.suffix.lower() not in {".cls",".sty",".bst",".otf",".ttf",".pfb",".tfm"} or not p.is_file():continue
            if str(p) not in names:names[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
    version=subprocess.run([engine,"--version"],capture_output=True,text=True,timeout=15)
    return dict(engine=engine,version=version.stdout.splitlines()[:2],loaded_files=names)
