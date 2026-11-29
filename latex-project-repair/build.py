import argparse
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from project import prepare, select_engine
from environment import environment

def execute(args,cwd,log):
    try:
        with log.open("wb") as output:
            p=subprocess.run(args,cwd=cwd,stdout=output,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=90)
        return p.returncode
    except (OSError,subprocess.TimeoutExpired) as exc:
        with log.open("a") as output:output.write("\n"+str(exc))
        return 1

def diagnostics(log):
    issues=[]
    for line in log.splitlines():
        match=re.match(r"^(.+?\.(?:tex|cls|sty)):(\d+):\s*(.+)",line)
        if match:
            issues.append(dict(kind="error",file=match[1],line=int(match[2]),message=match[3]))
        elif line.startswith("!"):
            issues.append(dict(kind="error",message=line))
    return issues

def run(source,out,main=None,engine="auto"):
    out=out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    logs=out/"logs";logs.mkdir()
    result=dict(status="failed",commands=[],issues=[])
    try:
        entry=prepare(source,out/"project",main)
        result["main"]=str(entry.relative_to(out/"project"))
        engine,result["engine_basis"]=select_engine(entry,engine)
        cmd=[engine,"-no-shell-escape","-halt-on-error","-interaction=nonstopmode","-file-line-error","-recorder","./"+entry.name]
        bib_state=None
        previous=None
        for turn in range(1,6):
            log=logs/f"tex-{turn}.txt"
            rc=execute(cmd,entry.parent,log)
            result["commands"].append(dict(argv=cmd,exit=rc,log=log.name))
            result["issues"]=diagnostics(log.read_text(errors="replace"))
            if rc:
                if not result["issues"]:
                    result["issues"].append(dict(kind="execution",message=log.read_text(errors="replace")[-1500:] or "Compiler failed with empty log"))
                break
            aux=entry.with_suffix(".aux")
            bcf=entry.with_suffix(".bcf")
            auxfiles=[aux] if aux.exists() else []
            controls=[]
            visited=set()
            while auxfiles:
                path=auxfiles.pop()
                if path in visited:continue
                visited.add(path)
                lines=path.read_text(errors="replace").splitlines()
                controls.extend(line for line in lines if line.startswith((r"\citation",r"\bibstyle",r"\bibdata")))
                for child in re.findall(r"\\@input\{([^{}]+\.aux)\}","\n".join(lines)):
                    part=(entry.parent/child).resolve()
                    if entry.parent.resolve() in part.parents and part.is_file():auxfiles.append(part)
            backend="biber" if bcf.exists() else "bibtex" if any(l.startswith(r"\bibdata") for l in controls) else None
            if backend:
                control=bcf.read_bytes() if backend=="biber" else "\n".join(controls).encode()
                if control!=bib_state:
                    args=[backend,entry.stem]
                    blog=logs/f"{backend}-{turn}.txt"
                    code=execute(args,entry.parent,blog)
                    result["commands"].append(dict(argv=args,exit=code,log=blog.name))
                    if code:
                        result["issues"].append(dict(kind="bibliography",message=blog.read_text(errors="replace")[-2000:]))
                        break
                    bib_state=control
                    previous=None
                    continue
            state={str(f.relative_to(entry.parent)):hashlib.sha256(f.read_bytes()).hexdigest()
                   for ext in (".aux",".toc",".out",".lof",".lot",".bcf",".bbl") for f in entry.parent.rglob("*"+ext)}
            if state!=previous:
                previous=state
                continue
            final=entry.with_suffix(".log").read_text(errors="replace")
            for line in final.splitlines():
                if line.startswith(("Overfull ", "Missing character:")):
                    result["issues"].append(dict(kind="layout",message=line))
                if re.search(r"undefined (?:references|citations)|(?:Citation|Reference).*undefined|multiply.defined|Rerun to get|Please rerun",line,re.I):
                    result["issues"].append(dict(kind="reference",message=line))
            if entry.with_suffix(".pdf").is_file():
                result["status"]="partial" if result["issues"] else "success"
            break
        else:
            result["status"]="partial"
            result["issues"].append(dict(kind="convergence",message="Auxiliary state still changing after five passes"))
        if shutil.which(engine):
            result["environment"]=environment(entry,engine)
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        result["issues"].append(dict(kind="error",message=str(exc)))
    (out/"build.json").write_text(json.dumps(result,ensure_ascii=False,indent=2))
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source",type=Path);p.add_argument("out",type=Path);p.add_argument("--main");p.add_argument("--engine",choices=["auto","pdflatex","xelatex","lualatex"],default="auto")
    a=p.parse_args();r=run(a.source,a.out,a.main,a.engine);print(r["status"],r["issues"][:2]);raise SystemExit(int(r["status"]!="success"))
