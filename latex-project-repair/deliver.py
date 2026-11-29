"""Build reviewed editable sources; export the clean source tree, PDF and evidence."""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
from build import run
from check_pdf import inspect
from project import prepare

def deliver(source,out,main,engine,checks):
    out=out.resolve()
    if source.resolve()==out or source.resolve() in out.parents:
        raise ValueError("Choose a fresh delivery directory outside source")
    out.mkdir(parents=True,exist_ok=False)
    build=out/"build"
    result=run(source,build,main,engine)
    report={"status":result["status"],"build_record":"build/build.json","issues":result["issues"]}
    if "main" in result:
        # Copy submitted source, not intermediate products left by the TeX runs.
        root=out/"source"
        prepare(source,root,result["main"])
        files=[f for f in sorted(root.rglob("*")) if f.is_file()]
        report["sources"]={str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
        with ZipFile(out/"source.zip","w",ZIP_DEFLATED) as z:
            for f in files:z.write(f,f.relative_to(root))
        pdf=(build/"project"/result["main"]).with_suffix(".pdf")
        if pdf.exists() and result["status"]!="failed":
            shutil.copyfile(pdf,out/"manuscript.pdf")
            report["pdf"]="manuscript.pdf"
            if checks:
                try:
                    review=inspect(pdf,json.loads(checks.read_bytes()))
                    report["visible_review"]=review
                    if not review["passed"]:report["status"]="partial"
                except (ValueError,OSError,RuntimeError,KeyError,subprocess.SubprocessError) as exc:
                    report["issues"].append(dict(kind="pdf_review",message=str(exc)))
                    report["status"]="partial"
    (out/"delivery.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source",type=Path);p.add_argument("out",type=Path)
    p.add_argument("--main");p.add_argument("--engine",default="auto");p.add_argument("--checks",type=Path)
    a=p.parse_args();r=deliver(a.source,a.out,a.main,a.engine,a.checks)
    print(r["status"]);raise SystemExit(int(r["status"]!="success"))
