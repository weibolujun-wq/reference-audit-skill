"""Exercise the installed skill through normal entry points, in a fresh folder."""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile
HERE=Path(__file__).resolve().parent

def test(work):
    work=work.resolve()
    work.mkdir(parents=True,exist_ok=False)
    fixture=json.loads((HERE/"writing-fixture.json").read_bytes())
    for directory in ("template","materials"):
        target=work/directory;target.mkdir()
        for name,text in fixture[directory].items():
            (target/name).write_text(text,encoding="utf-8")
    checks=work/"checks.json"
    checks.write_text(json.dumps(fixture["checks"]))
    def run(name,*args):
        subprocess.run([sys.executable,"-B",str(HERE/name),*map(str,args)],check=True)
    run("author.py",work/"template",work/"materials",HERE/"author-example.json",work/"authored")
    run("deliver.py",work/"authored/project",work/"delivery","--checks",checks)
    with ZipFile(work/"delivery/source.zip") as z:
        assert set(z.namelist())=={"main.tex"}
        z.extractall(work/"reopened")
    run("deliver.py",work/"reopened",work/"second","--checks",checks)
    for d in ("delivery","second"):
        result=json.loads((work/d/"delivery.json").read_bytes())
        assert result["status"]=="success" and len(result["visible_review"]["checks"])==4
    print("Clean source archive rebuilt and four visible anchors confirmed twice.")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out",type=Path)
    test(p.parse_args().out)
