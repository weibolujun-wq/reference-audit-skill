"""Export an evidence matrix from the reviewed case plan, using citation IDs as joins."""
import argparse
import csv
import json
from pathlib import Path

def export(audit, path):
    evidence={e["id"]:e for e in audit["evidence"]}
    sources={s["id"]:s for s in audit["sources"]}
    with path.open("w",encoding="utf-8",newline="") as out:
        w=csv.writer(out)
        w.writerow(["section_role","claim_id","published_sentence","source","source_role","citation","locator","quote","argument","scope","needs_review"])
        for c in audit["claims"]:
            for eid in c["evidence"] or [""]:
                e=evidence.get(eid,{})
                key=e.get("source","")
                s=sources.get(key,{})
                w.writerow([c["role"],c["id"],c["rendered"] or "",key,s.get("role",""),s.get("identifier",""),e.get("passage",eid),e.get("quote",""),c["reason"],c.get("scope","")," | ".join(c["issues"])])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("audit",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args();export(json.loads(a.audit.read_bytes()),a.out)
