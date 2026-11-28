"""Run inventory, reviewed numeric mapping, and rendering in a fresh directory."""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from cite import HERE, dump
from numeric import apply

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("body","library","crosswalk","out"):
        p.add_argument(name,type=Path)
    p.add_argument("--style",default="gb")
    p.add_argument("--decisions",type=Path,help="Reviewed anchor array, overriding automatic anchors by span; permits zero-width insertions")
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    cli=[sys.executable,str(HERE/"cite.py")]
    inv=a.out/"inventory"
    subprocess.run([*cli,"inspect",str(a.body),str(a.library),str(inv)],check=True)
    plan=apply(json.loads((inv/"plan.json").read_bytes()),json.loads(a.crosswalk.read_bytes()))
    by_span={(x['start'],x['end']):x for x in plan['anchors']}
    if a.decisions:
        used=set()
        for item in json.loads(a.decisions.read_bytes()):
            pos=(item['start'],item['end'])
            if pos in used:
                p.error(f'duplicate reviewed position {pos}')
            used.add(pos)
            for link in item.get('links',[]):
                if link.get('source'):
                    link['source']=str((a.decisions.parent/link['source']).resolve())
            by_span[pos]=item
    plan['anchors']=sorted(by_span.values(),key=lambda x:(x['start'],x['end']))
    path=a.out/"plan.json";dump(path,plan)
    subprocess.run([*cli,"build",str(a.body),str(a.library),str(a.out/'final'),'--plan',str(path),'--style',a.style],check=True)

if __name__=="__main__":
    main()
