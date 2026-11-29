"""Project PDF layout evidence into stable, section-aware text and table anchors."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def extract(path):
    parser=Path(__file__).parent/'pdf'/'parse_pdf.py'
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable,str(parser),str(path),'--out',tmp],stdout=subprocess.DEVNULL,check=False)
        d=json.loads((Path(tmp)/'evidence.json').read_bytes())
    section_ids={s['id']:s['title'] for s in d.get('sections',[])}
    blocks=[];issues=[{'issue':msg} for msg in d['issues']]
    for p in d['pages']:
        issues.extend({'page':p['page'],'issue':msg} for msg in p['issues'])
        paras={v['line_ids'][0]:v for v in p['paragraphs']}
        lines={v['id']:v for v in p['lines']}
        tables={v['id']:v for v in p['tables']}
        for line in lines.values():
            section=[section_ids[k] for k in line.get('section_path',[]) if k in section_ids]
            base=dict(page=p['page'],section_hint=section[-1] if section else '[opening / heading not identified]',section_path=section)
            def add(key,box,txt,role):
                blocks.append(dict(base,id=d['sha256'][:10]+'-'+key,bbox=box,text=txt,kind=role,heading_start=role=='heading'))
            if line['id'] in tables:
                table=tables[line['id']]
                for i,row in enumerate(table['rows'],1):
                    values=[]
                    for c in row:
                        if not c:values.append('∅');continue
                        runs=c.get('script_runs',[])
                        values.append(''.join({'super':'^','sub':'_'}.get(r['position'],'')+r['text'] for r in runs) if runs else c['text'])
                    boxes=[c['bbox'] for c in row if c]
                    if boxes:add(table['id']+f'-r{i}',[op(b[k] for b in boxes) for k,op in enumerate([min,min,max,max])],' | '.join(values),'table_row')
            elif line['id'] in paras:
                para=paras[line['id']];add(para['id'],para['bbox'],para['text'],'paragraph')
            elif line['role']!='text':
                add(line['id'],line['bbox'],line['text'],line['role'])
    return dict(document=d['source'],sha256=d['sha256'],issues=issues,blocks=blocks)
