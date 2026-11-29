"""Check reviewer-selected visible facts with Poppler layout text extraction."""
import argparse
import json
import re
import subprocess
from pathlib import Path

def inspect(pdf,checks):
    text=subprocess.check_output(["pdftotext","-layout",str(pdf),"-"],text=True)
    pages=text.split("\f")
    if pages and pages[-1]=="":pages.pop()  # Poppler terminator; interior blank pages count.
    rows=[]
    for item in checks:
        query=" ".join(item["text"].split())
        if not query:raise ValueError("Empty PDF check")
        expression=re.escape(query)
        if query[0].isalnum():expression=r"(?<!\w)"+expression
        if query[-1].isalnum():expression+=r"(?!\w)"
        if query[-1].isdigit():expression+=r"(?![.,]\d)"
        pattern=re.compile(expression)
        targets=[]
        for i,page in enumerate(pages,1):
            units=page.splitlines() if item.get("same_line") else [page]
            if any(pattern.search(" ".join(unit.split())) for unit in units):targets.append(i)
        expected=item.get("page")
        rows.append(dict(item,found_pages=targets,passed=expected in targets if expected else bool(targets)))
    return dict(pages=len(pages),checks=rows,passed=bool(rows) and all(r["passed"] for r in rows))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("pdf",type=Path);p.add_argument("checks",type=Path);p.add_argument("report",type=Path)
    a=p.parse_args();r=inspect(a.pdf,json.loads(a.checks.read_bytes()));a.report.write_text(json.dumps(r,ensure_ascii=False,indent=2));raise SystemExit(int(not r["passed"]))
