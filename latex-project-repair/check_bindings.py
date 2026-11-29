"""Reproduce a decoy-table control and independently rebuild the repaired ZIP."""
import json
import sys
from pathlib import Path
from zipfile import ZipFile
from bindings import inspect
from build import run
from check_pdf import inspect as check_pdf
from revise import revise

def test(out):
    example=json.loads(Path(__file__).with_name("binding-example.json").read_bytes())
    out.mkdir(parents=True,exist_ok=False)
    for section,folder in (("project","input"),("materials","facts")):
        dest=out/folder;dest.mkdir()
        for name,data in example[section].items():(dest/name).write_text(data)
    project=out/"input";contract=out/"contract.json";contract.write_text(json.dumps(example["contract"]))
    checks=out/"checks.json";checks.write_text(json.dumps(example["checks"]))
    before,_=inspect(project,contract)
    assert sum(f["status"]=="mismatch" for f in before)==4
    assert revise(project,contract,out/"audit",checks=checks)["status"]=="partial"
    assert revise(project,contract,out/"fix",main="main.tex",checks=checks,fix=True)["status"]=="success"
    archive=out/"fix/delivery/source.zip"; unpack=out/"unpacked"
    with ZipFile(archive) as z:z.extractall(unpack)
    assert all(f["status"]=="match" for f in inspect(unpack,contract)[0])
    assert run(unpack,out/"clean")["status"]=="success"
    assert check_pdf(out/"clean/project/main.pdf",example["checks"])["passed"]
    original=(project/"results.tex").read_text();restored=(unpack/"results.tex").read_text()
    assert restored.count(r"\label{tab:control}")==1 and restored.split("Independent check")[1]==original.split("Independent check")[1]
    # Ambiguous row names and changed shapes remain unresolved.
    f=out/"facts/data.csv"; f.write_text(f.read_text().replace("B,","A,"))
    assert any(r["status"]=="review" and "Nonunique" in r.get("reason","") for r in inspect(unpack,contract)[0])
    print("Four independently localized discrepancies; six source bindings match after repair. ZIP rebuilt and rendered checks passed.")
if __name__=="__main__":test(Path(sys.argv[1]))
