"""Check reviewer-selected visible facts with Poppler layout text extraction."""
import argparse
import json
import re
import subprocess
from pathlib import Path

def inspect(pdf,checks):
    text=subprocess.check_output(["pdftotext","-layout",str(pdf),"-"],text=True)
    pages=[" ".join(p.split()) for p in text.split("\f") if p.strip()]
    rows=[]
    for item in checks:
        targets=[i+1 for i,page in enumerate(pages) if item["text"] in page]
        expected=item.get("page")
        rows.append(dict(item,found_pages=targets,passed=expected in targets if expected else bool(targets)))
    return dict(pages=len(pages),checks=rows,passed=bool(rows) and all(r["passed"] for r in rows))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("pdf",type=Path);p.add_argument("checks",type=Path);p.add_argument("report",type=Path)
    a=p.parse_args();r=inspect(a.pdf,json.loads(a.checks.read_bytes()));a.report.write_text(json.dumps(r,ensure_ascii=False,indent=2));raise SystemExit(int(not r["passed"]))
