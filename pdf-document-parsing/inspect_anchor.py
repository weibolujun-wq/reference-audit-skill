"""Render the original page region tied to an evidence ID. Never crop a different PDF version."""
import argparse
import hashlib
import json
from pathlib import Path
try:
    import pymupdf as fitz
except ImportError:
    import fitz


def locate(page, anchor):
    for obj in [*page.get('tables',[]),*page.get('paragraphs',[]),*page.get('lines',[])]:
        if obj['id']==anchor: return obj
    for table in page['tables']:
        for line in table.get('source_lines',[]):
            if line['id']==anchor: return line
    return None


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source',type=Path);ap.add_argument('index',type=Path)
    ap.add_argument('anchor');ap.add_argument('png',type=Path)
    ap.add_argument('--cell',nargs=2,type=int,metavar=('ROW','COL'))
    args=ap.parse_args()
    if args.png.suffix.lower()!='.png' or args.png.resolve() in (args.source.resolve(),args.index.resolve()):
        ap.error('Choose a separate .png output path')
    evidence=json.loads(args.index.read_bytes())
    if hashlib.sha256(args.source.read_bytes()).hexdigest()!=evidence['sha256']:ap.error('PDF version mismatch')
    for page in evidence['pages']:
        item=locate(page,args.anchor)
        if item is None:continue
        box=item['bbox']
        if args.cell:
            r,c=args.cell
            rows=item.get('rows',[])
            if not (1<=r<=len(rows) and 1<=c<=len(rows[r-1])):ap.error('Cell outside table')
            cell=rows[r-1][c-1]
            if not cell:ap.error('No independent cell at this slot. Use its spanning cell origin.')
            box=cell['bbox']
        with fitz.open(args.source) as doc:
            original=doc[page['page']-1]
            if page.get('rotation') is not None:original.set_rotation(0)
            clip=(fitz.Rect(box)+(-6,-6,6,6)) & original.rect
            original.get_pixmap(matrix=fitz.Matrix(2.5,2.5),clip=clip,alpha=False).save(str(args.png))
        break
    else:ap.error('Anchor not present in index')
