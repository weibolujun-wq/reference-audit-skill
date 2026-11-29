"""Index local PDF, Markdown or text sources with stable physical evidence anchors."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path
from xml.etree import ElementTree as ET


def clean(text):
    return ' '.join(unicodedata.normalize('NFC', text).split())


def heading(line):
    s=line.strip()
    if s.startswith('#'):
        return s.lstrip('# ').strip()
    if len(s)>100 or not s: return None
    if re.fullmatch(r'(abstract|introduction|background|methods?( and materials)?|materials and methods|results?( and discussion)?|discussion|limitations?|conclusions?|references|摘要|引言|研究方法|实验结果|讨论|局限性|结论|参考文献)',s,re.I):
        return s
    if re.fullmatch(r'(?:\d+(?:\.\d+)*\.?\s+[^\d].{0,70}|第[一二三四五六七八九十\d]+[章节].{1,45})',s) and not re.search(r'[。;:;!?]$',s): return s
    return None


def text_blocks(path):
    text=path.read_text(encoding='utf-8-sig')
    for n,page in enumerate(text.split('\f'),1):
        para=[]
        for line in [*page.splitlines(),'']:
            if not line.strip() or heading(line):
                if para: yield n,None,'\n'.join(para)
                para=[]
                if line.strip(): yield n,None,line
            else: para.append(line)


def index(path):
    if path.suffix.lower()=='.pdf':
        from pdf_index import extract
        return extract(path)
    if path.suffix.lower() not in ('.md','.txt','.markdown'):
        raise ValueError('Supply a PDF or verified UTF-8 text/Markdown')
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    section='[opening / heading not identified]'
    blocks=[];issues=[];counts={}
    stream=text_blocks(path)
    for page,bbox,text in stream:
        if not text.strip():
            issues.append({'page':page,'issue':'No readable text. Render and inspect the page or use OCR.'})
            continue
        raw_lines=text.strip().splitlines()
        title=heading(raw_lines[0])
        if title: section=title
        counts[page]=counts.get(page,0)+1
        blocks.append({'id':f'{digest[:10]}-p{page}-b{counts[page]}','page':page,'bbox':bbox,
                       'section_hint':section,'heading_start':bool(title),'text':text})
    if not blocks: issues.append({'issue':'No usable passages'})
    return {'document':path.name,'sha256':digest,'blocks':blocks,'issues':issues}


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('material',type=Path);ap.add_argument('out',type=Path);args=ap.parse_args()
    if args.material.resolve()==args.out.resolve():ap.error('Index must have a separate output path')
    try: data=index(args.material)
    except (ValueError,OSError,RuntimeError,ET.ParseError,subprocess.TimeoutExpired) as exc:
        data={'document':args.material.name,'blocks':[],'issues':[{'issue':str(exc)}]}
    args.out.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    raise SystemExit(0 if data['blocks'] else 2)
