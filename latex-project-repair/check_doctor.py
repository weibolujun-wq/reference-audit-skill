"""Run real TeX on an illustrative manuscript, its ZIP, and two ambiguous inputs."""
import argparse
import hashlib
import json
import shutil
import zipfile
from pathlib import Path

from doctor import run_doctor
from check_pdf import inspect


def verify(ok, label):
    if not ok:
        raise AssertionError(label)
    print("PASS", label)


def test(out):
    out.mkdir(parents=True, exist_ok=False)
    source = out/"project"
    files = json.loads(Path(__file__).with_name("doctor-example.json").read_bytes())
    bundle = out/"input.zip"
    with zipfile.ZipFile(bundle, "w") as archive:
        for name, body in files.items():
            path = source/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body)
            archive.write(path, name)
    for incoming, name in ((source, "directory"), (bundle, "zip")):
        dest = out/name
        r = run_doctor(incoming, dest, "main.tex")
        verify(r["status"] == "success" and r["rendered_text_equal"], name+" delivery and fresh ZIP rebuild")
        verify(all((dest/v["path"]).is_file() and v["width"]>0 for v in r["visual_review"]["pages"]) and r["visual_review"]["pages"],"openable rendered page preview")
        verify([f["kind"] for f in r["changes"]] == ["resource_path", "package"], "two compiler-evidenced fixes in order")
        verify([step["status"] for step in r["rounds"]] == ["failed","failed","success"], "first defect does not mask a later defect")
        verify(inspect(dest/r["pdf"], [{"text": "Baseline 2.50","same_line": True}, {"text": "Revised 1.75","same_line": True}, {"text": "Table 1"}])["passed"],"two printed measurements and cross-reference")
        verify((dest/r["rebuild_guide"]).is_file() and hashlib.sha256((dest/r["editable"]).read_bytes()).hexdigest() == r["source_zip_sha256"],"release recipe and source fingerprint")
    verify(all((source/f).read_text() == body for f,body in files.items()),"original project untouched")
    (source/"Alternate").mkdir()
    shutil.copy(source/"Body/Results.tex", source/"Alternate/results.tex")
    r=run_doctor(source,out/"ambiguous","main.tex")
    cause=r["rounds"][0]["diagnosis"]
    verify(not r["changes"] and len(cause["candidates"])==2 and "pdf" not in r,"two matching resources retained for author selection")
    (source/"main.tex").write_text(files["main.tex"].replace(r"\input{results}",r"\unreportedScientificOperator"))
    r=run_doctor(source,out/"unknown","main.tex")
    verify(not r["changes"] and (out/"unknown"/r["editable"]).exists() and "pdf" not in r,"unknown scientific macro preserved in editable handoff")
    (out/"bad.zip").write_bytes(b"not a zip")
    r=run_doctor(out/"bad.zip",out/"invalid")
    verify(r["stage"]=="input" and (out/"invalid/report.json").exists(),"damaged input gets a structured error record")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    test(parser.parse_args().out)
