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

ENGINES=("pdflatex","xelatex","lualatex")

def select_engine(entry, requested):
    """Honor explicit case settings, then an editor directive, then the preamble."""
    if requested!="auto":
        if requested not in ENGINES:raise ValueError("Unsupported engine: "+requested)
        return requested,"case selection"
    source=entry.read_text(encoding="utf-8",errors="replace")
    magic=re.search(r"(?im)^\s*%\s*!\s*TeX\s+(?:TS-)?program\s*=\s*([\w-]+)",source)
    if magic:
        name=magic[1].lower()
        if name not in ENGINES:raise ValueError("Unknown TeX directive: "+name+"; specify --engine")
        return name,"main-file directive"
    preamble=re.sub(r"(?m)(?<!\\)%.*$","",source).partition(r"\begin{document}")[0]
    # Resolve literal relative preamble inputs. The engine must be selected before TeX can read them.
    visited={entry.resolve()}
    def expand(text,depth=0):
        if depth>=8:return text
        def include(m):
            child=entry.parent/m[1]
            if not child.suffix:child=child.with_suffix(".tex")
            child=child.resolve()
            if entry.parent.resolve() not in child.parents or child in visited or not child.is_file():return ""
            visited.add(child)
            inner=re.sub(r"(?m)(?<!\\)%.*$","",child.read_text(errors="replace"))
            return expand(inner,depth+1)
        return re.sub(r"\\input\s*\{([\w./-]+)\}",include,text)
    preamble=expand(preamble)
    packages=set()
    for group in re.findall(r"\\(?:usepackage|RequirePackage)\s*(?:\[[^\]]*\]\s*)?\{([^}]+)\}",preamble):
        packages.update(name.strip() for name in group.split(","))
    if packages & {"luacode","luatexja","luaotfload"}:return "lualatex","Lua-specific preamble"
    if packages & {"fontspec","unicode-math","xeCJK"}:return "xelatex","Unicode-font preamble"
    return "pdflatex","default"
