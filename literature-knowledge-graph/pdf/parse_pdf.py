#!/usr/bin/env python3
"""Build a page-addressable evidence index from a local PDF."""
import argparse
import collections
import csv
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

from layout import annotate, center, reading_order, rect, three_column_order
from document_structure import structure, as_html
from evidence_tools import display, other_elements
from tables import caption_numeric_tables, extract_tables
from table_links import link_continuations

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
        if not hasattr(fitz, 'open'):
            fitz = None
    except ImportError:
        fitz = None


def command(args, timeout=50):
    run = subprocess.run(args, capture_output=True, timeout=timeout)
    if run.returncode:
        raise ValueError(run.stderr.decode('utf8', 'replace').strip()[-400:] or f'{args[0]} returned {run.returncode}')
    return run.stdout


def native_page(page):
    rotation = page.rotation
    if rotation:
        page.set_rotation(0)
    lines, images = [], []
    # The image blocks are indexed separately without decoding embedded image bytes.
    for block in page.get_text('dict', flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)['blocks']:
        for line in block.get('lines', []):
            spans = [s for s in line['spans'] if s['text']]
            if not spans:
                continue
            text = ''.join(s['text'] for s in spans)
            if not text.strip():
                continue
            record = {'text':text,'bbox':[round(n,2) for n in line['bbox']]}
            record['source_block']=block.get('number')
            record['font_size']=round(max(s['size'] for s in spans),2)
            if any(s['flags'] & 16 for s in spans): record['bold'] = True
            if len(spans)>1 or any(s['flags'] & 1 for s in spans):
                record['spans']=[{'text':s['text'],'bbox':[round(v,2) for v in s['bbox']],
                                  'baseline_y':round(s['origin'][1],2),'size':round(s['size'],2),
                                  'superscript_flag':bool(s['flags']&1)} for s in spans]
            if abs(line.get('dir',(1,0))[1])>.1: record['direction']=list(line['dir'])
            lines.append(record)
    for img in page.get_image_info():
        images.append([round(v,2) for v in img['bbox']])
    words=[{'bbox':w[:4],'text':w[4]} for w in page.get_text('words')]
    issues=[]
    try:
        tables=extract_tables(page,words,lines)
    except Exception as exc:
        issues.append(f'Table pass unavailable: {type(exc).__name__}: {exc}')
        tables=[]
    return dict(width=page.rect.width,height=page.rect.height,rotation=rotation,
                lines=lines,tables=tables,image_boxes=images,issues=issues,method='pdf_text')


def poppler_page(path, n):
    data=command(['pdftotext','-f',str(n),'-l',str(n),'-bbox-layout','-enc','UTF-8',str(path),'-'])
    root=ET.fromstring(data)
    page=root.find('.//{*}page')
    if page is None:
        raise ValueError('Poppler returned no page geometry')
    lines=[]
    positioned_words=[]
    block_ids={id(node):i for i,block in enumerate(page.findall('.//{*}block')) for node in block.findall('{*}line')}
    for node in page.findall('.//{*}line'):
        words=node.findall('{*}word')
        if words:
            positioned_words.extend({'text':w.text or '', 'bbox':[float(w.get(k)) for k in ('xMin','yMin','xMax','yMax')]} for w in words if w.text)
            lines.append({'source_block':block_ids.get(id(node)),'bbox':[float(node.get(k)) for k in ('xMin','yMin','xMax','yMax')],
                          'text':' '.join(w.text or '' for w in words)})
    return dict(width=float(page.get('width')),height=float(page.get('height')),rotation=None,
                lines=lines,tables=caption_numeric_tables(positioned_words,lines,float(page.get('width'))),
                image_boxes=[],issues=['Poppler fallback: numeric tables near captions are inferred. Vector grids, image boxes and baseline geometry unavailable.'],
                method='poppler_bbox')


def ocr_page(path,n,page,doc,lang):
    with tempfile.TemporaryDirectory() as tmp:
        stem=Path(tmp)/'page'
        if doc is not None:
            pix=doc[n-1].get_pixmap(dpi=200,alpha=False)
            pix.save(str(stem)+'.png')
            sx,sy=page['width']/pix.width,page['height']/pix.height
        else:
            command(['pdftoppm','-f',str(n),'-l',str(n),'-r','200','-singlefile','-png',str(path),str(stem)])
            import struct
            width,height=struct.unpack('>II',Path(str(stem)+'.png').read_bytes()[16:24])
            sx,sy=page['width']/width,page['height']/height
        tsv=command(['tesseract',str(stem)+'.png','stdout','-l',lang,'--psm','3','tsv'],timeout=75)
        grouped=collections.defaultdict(list)
        for row in csv.DictReader(io.StringIO(tsv.decode('utf8','replace')),delimiter='\t',quoting=csv.QUOTE_NONE):
            if row['level']!='5' or not (row.get('text') or '').strip(): continue
            x,y,w,h=[int(row[k]) for k in ('left','top','width','height')]
            grouped[(row['block_num'],row['par_num'],row['line_num'])].append(
                (row['text'],[x*sx,y*sy,(x+w)*sx,(y+h)*sy],float(row['conf'])))
        return [{'text':' '.join(w[0] for w in words),'bbox':rect(w[1] for w in words),
                 'min_word_confidence':round(min(w[2] for w in words),1),'method':'ocr'}
                for words in grouped.values()]


def organize(page, n):
    lines=page['lines']
    for i,line in enumerate(lines,1):
        line['id']=f'p{n}-l{i}'
    for j,table in enumerate(page['tables'],1):
        table['id']=f'p{n}-t{j}'
        b=table['bbox']
        contents=[]
        kept=[]
        for line in lines:
            cx,cy=center(line['bbox'])
            (contents if b[0]-1<=cx<=b[2]+1 and b[1]-1<=cy<=b[3]+1 else kept).append(line)
        table['source_lines']=contents
        lines=kept+[{'id':table['id'],'bbox':b,'text':f"[Table {table['id']}]"}]
    triple=three_column_order(lines,page['width'])
    if triple:
        page['lines'],page['column_gutters']=triple
        page['gutter_x']=None
    else:
        page['lines'],page['gutter_x']=reading_order(lines,page['width'])
        page['column_gutters']=[] if page['gutter_x'] is None else [page['gutter_x']]
    page['page']=n
    if not page['lines']:
        page['issues'].append('No readable lines; inspect the page image.')
    if any('\ufffd' in l['text'] for l in lines):
        page['issues'].append('Unicode replacement character in decoded text; verify glyphs against the scan.')
    if any('direction' in l for l in lines):
        page['issues'].append('Rotated text detected; verify its position in the sequence.')


def write_outputs(out, result):
    out.mkdir(exist_ok=True,parents=True)
    for name,content in [('evidence.json',json.dumps(result,ensure_ascii=False,indent=1)),('reading.md',render(result)),('document.html',as_html(result))]:
        target=out/name
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf8',dir=out,delete=False) as tmp:
            tmp.write(content+'\n')
        Path(tmp.name).replace(target)


def render(result):
    parts=[f"# {result['source']}",f"Status: {result['status']}"]
    for page in result['pages']:
        parts.append(f"\n## PDF page {page['page']}\n")
        tables={t['id']:t for t in page['tables']}
        for line in page['lines']:
            t=tables.get(line['id'])
            if t:
                parts.append(f"[{t['id']}]")
                for row in t['rows']:
                    parts.append(' | '.join(display(c).replace('\n',' / ') if c else '∅' for c in row))
            else:
                parts.append(f"[{line['id']}; {line.get('role','text')}] {display(line)}")
        parts.extend('Review: '+e for e in page['issues'])
    parts.extend('Review: '+e for e in result['issues'])
    return '\n'.join(parts)


def page_numbers(spec,total):
    if not spec: return list(range(1,total+1))
    indices=set()
    for term in spec.split(','):
        if not re.fullmatch(r'\d+(?:-\d+)?',term): raise ValueError('Invalid page range')
        a,*end=map(int,term.split('-'))
        b=end[0] if end else a
        if not 1<=a<=b<=total: raise ValueError(f'Page range {term} outside 1..{total}')
        indices.update(range(a,b+1))
    return sorted(indices)


def run(args):
    source=args.pdf.resolve()
    result={'source':source.name,'sha256':None,'status':'failed','issues':[],'pages':[],
            'coordinates':'physical PDF page, 1-based; [x0,y0,x1,y1] in points from top left of the extraction canvas; width and height on each page'}
    doc=None
    try:
        with source.open('rb') as handle:
            result['sha256']=hashlib.file_digest(handle,'sha256').hexdigest() if hasattr(hashlib,'file_digest') else hashlib.sha256(handle.read()).hexdigest()
        if fitz is not None and not args.poppler:
            doc=fitz.open(source)
            if doc.needs_pass: raise ValueError('Password required to read this PDF.')
            total=len(doc)
            result['pdf_metadata']={k:v for k,v in (doc.metadata or {}).items() if k in ('title','author','subject','keywords') and v}
            result['backend']='PyMuPDF '+str(fitz.VersionBind)
        else:
            metadata=command(['pdfinfo',str(source)]).decode('utf8','replace')
            result['backend']='Poppler bbox'
            total=int(re.search(r'(?m)^Pages:\s+(\d+)',metadata)[1])
        requested=page_numbers(args.pages,total)
        result.update(page_count=total,requested_pages=requested)
        for n in requested:
            try:
                page=native_page(doc[n-1]) if doc is not None else poppler_page(source,n)
                if doc is not None:
                    page['pdf_page_label']=doc[n-1].get_label() or None
                chars=sum(len(l['text'].strip()) for l in page['lines'])
                area=max(1,page['width']*page['height'])
                large_image=any((b[2]-b[0])*(b[3]-b[1])>.38*area for b in page['image_boxes'])
                if chars==0 or (chars<90 and large_image):
                    if args.no_ocr or not shutil.which('tesseract'):
                        page['issues'].append('Image/sparse page: OCR disabled or unavailable; inspect rendered page.')
                    else:
                        try:
                            recognized=ocr_page(source,n,page,doc,args.lang)
                            if recognized:
                                page['native_sparse_lines']=page['lines']
                                page['lines']=recognized
                                page['method']='ocr'
                                page['issues'].append('OCR transcription; verify digits, scripts, formulae and tables visually.')
                            else: page['issues'].append('OCR returned no words.')
                        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
                            page['issues'].append(f'OCR unavailable: {exc}')
                organize(page,n)
                result['pages'].append(page)
            except Exception as exc:
                result['issues'].append(f'Page {n} could not be indexed: {type(exc).__name__}: {exc}')
        link_continuations(result['pages'])
        annotate(result['pages'])
        structure(result)
        other_elements(result)
        has_text=any(p['lines'] for p in result['pages'])
        result['status']=('partial' if result['issues'] or any(p['issues'] for p in result['pages']) else 'indexed') if has_text else 'failed'
    except Exception as exc:
        result['issues'].append(f'{type(exc).__name__}: {exc}')
    finally:
        if doc is not None: doc.close()
    write_outputs(args.out,result)
    print(json.dumps({'status':result['status'],'pages':len(result['pages']),'issues':result['issues']},ensure_ascii=False))
    return 2 if result['status']=='failed' else 0


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('pdf',type=Path)
    ap.add_argument('--out',required=True,type=Path)
    ap.add_argument('--pages',help='Physical pages, e.g. 1,3-5; omitted means all pages')
    ap.add_argument('--lang',default='eng',help='Installed Tesseract language(s), e.g. chi_sim+eng')
    ap.add_argument('--no-ocr',action='store_true')
    ap.add_argument('--poppler',action='store_true',help='Use bounding-box fallback')
    sys.exit(run(ap.parse_args()))
