"""Find source passages or compiled notes by keyword, section, field or alias."""
import argparse,json
from pathlib import Path
from index_paper import clean
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('file',type=Path);ap.add_argument('terms',nargs='*');ap.add_argument('--role');ap.add_argument('--outline',action='store_true');ap.add_argument('--limit',type=int,default=10);a=ap.parse_args()
    with a.file.open(encoding='utf8') as f:
        rows=[json.loads(l) for l in f if l.strip()] if a.file.suffix=='.jsonl' else json.load(f)['blocks']
    if a.outline:
        print(json.dumps(list(dict.fromkeys(r.get('section_hint',r.get('section','')) for r in rows)),ensure_ascii=False))
    else:
        hits=[]
        for r in rows:
            if a.role and r.get('role')!=a.role:continue
            body=clean(json.dumps(r,ensure_ascii=False)).casefold()
            if all(t.casefold() in body for t in a.terms):hits.append(r)
        print(json.dumps({'matched':len(hits),'items':hits[:a.limit]},ensure_ascii=False))
