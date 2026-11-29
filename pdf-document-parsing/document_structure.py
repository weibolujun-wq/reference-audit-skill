"""Build a reusable projection of the evidence index, retaining original line IDs."""
import re
from html import escape
from statistics import median
from layout import rect


def cluster_edges(values, tolerance=.7):
    groups=[]
    for value in sorted(values):
        if not groups or value-groups[-1][0]>tolerance: groups.append([])
        groups[-1].append(value)
    return [median(group) for group in groups]


def cell_geometry(table):
    if table['method']!='vector_grid':return
    from grid_span import span
    rows=table['rows']
    boxes=[cell['bbox'] for row in rows for cell in row if cell]
    xs=cluster_edges(v for b in boxes for v in [b[0],b[2]])
    ys=cluster_edges(v for b in boxes for v in [b[1],b[3]])
    if len(ys)!=len(rows)+1 or not all(len(r)==len(xs)-1 for r in rows):
        table['geometry_review']='Edges do not form a uniform logical grid';return
    placed=[];occupied=set()
    for i,row in enumerate(rows):
        for j,cell in enumerate(row):
            if cell is None:continue
            loc=span(cell['bbox'],xs,ys)
            if loc is None or loc[:2]!=(i,j):
                table['geometry_review']='Ambiguous cell origin';return
            _,_,h,w=loc
            slots={(r,c) for r in range(i,i+h) for c in range(j,j+w)}
            if occupied & slots:
                table['geometry_review']='Overlapping cell ownership';return
            occupied.update(slots);placed.append((cell,i,j,h,w))
    if len(occupied)!=(len(xs)-1)*(len(ys)-1):
        table['geometry_review']='Incomplete cell boundaries';return
    for cell,i,j,h,w in placed:
        cell.update(row=i+1,column=j+1,rowspan=h,colspan=w)
    table['grid_verified']=True


def script_runs(line):
    spans=line.get('spans',[])
    if len(spans)<2 or line.get('direction'):return []
    biggest=max(s['size'] for s in spans)
    bases=[s['baseline_y'] for s in spans if s['size']>=.95*biggest]
    y=median(bases)
    runs=[]
    for s in spans:
        delta=s['baseline_y']-y
        position='baseline'
        if s['size'] < .87*biggest and abs(delta)>.13*biggest:
            position='super' if delta<0 else 'sub'
        runs.append({'text':s['text'],'position':position,'bbox':s['bbox']})
    return runs if any(r['position']!='baseline' for r in runs) else []


def same_baseline(a,b):
    return abs((a[1]+a[3])-(b[1]+b[3])) < .65*max(a[3]-a[1],b[3]-b[1])


def structure(doc):
    sections=[]; stack=[]; last_page=None
    for page in doc['pages']:
        if last_page!=page['page']-1:stack=[]
        last_page=page['page']
        for table in page['tables']:
            cell_geometry(table)
            for row in table['rows']:
                for cell in row:
                    if cell:
                        runs=script_runs(cell)
                        if runs:cell['script_runs']=runs
        lines=page['lines']
        body_sizes=[l['font_size'] for l in lines if 'font_size' in l and len(l['text'])>=20]
        typical=median(body_sizes) if body_sizes else 10
        paragraphs=[]; equations=[]
        for i,line in enumerate(lines):
            text=line['text'].strip();role=line['role']
            previous=lines[i-1] if i else None
            # Some typeset headings place the numeric prefix in a separate PDF line.
            prefix=''
            if previous and line.get('bold') and re.fullmatch(r'(?:\d+|[A-Z])(?:\.\d+)*\.?',previous['text'].strip()) and same_baseline(previous['bbox'],line['bbox']) and 0<=line['bbox'][0]-previous['bbox'][2]<40:
                prefix=previous['text'].strip()+' '
            label=prefix+text
            numbered=re.fullmatch(r'((?:\d+|[A-Z])(?:\.\d+)*)(?:\.|\s)+([^\W\d_].{0,100})',label)
            roman=re.fullmatch(r'[IVXLCDM]{1,8}\.\s+[A-Z][A-Z &,:–-]{2,85}',text)
            if prefix.startswith(tuple('ABCDEFGHIJKLMNOPQRSTUVWXYZ')) and not previous.get('bold'):
                numbered=None
            if role=='heading' or roman or (numbered and line.get('bold') and len(text)<105):
                depth=1+numbered[1].count('.') if numbered else 1
                while stack and stack[-1]['depth']>=depth:stack.pop()
                node={'title':label,'depth':depth,'id':line['id'],'page':page['page'],'bbox':line['bbox'],
                      'parent':stack[-1]['id'] if stack else None}
                pieces=[previous,line] if prefix else [line]
                for following in lines[i+1:i+4]:
                    if not (following.get('bold') and line.get('source_block') is not None
                            and following.get('source_block')==line.get('source_block')
                            and abs(following['bbox'][0]-line['bbox'][0])<3
                            and following['bbox'][1]>pieces[-1]['bbox'][1]
                            and following['bbox'][1]-pieces[-1]['bbox'][3]<line.get('font_size',10)):
                        break
                    pieces.append(following)
                    following['role']='heading_continuation'
                    node['title']+=' '+following['text'].strip()
                node['line_ids']=[piece['id'] for piece in pieces]
                node['bbox']=rect([piece['bbox'] for piece in pieces])
                stack.append(node);sections.append(node);line['role']='heading'
            elif role=='text' and line.get('font_size',typical)<typical*.85 and line['bbox'][1]>.78*page['height'] and re.match(r'^\s*\d{1,2}\s*[^\d.\s]',text):
                line['role']='footnote_candidate'
            line['section_path']=[n['id'] for n in stack]
            runs=script_runs(line)
            if runs:
                line['script_runs']=runs
            operator=re.search(r'[=≈≤≥∑∫±]',text)
            inline=re.search(r'\(\s*\d+[a-z]?\s*\)\s*$', text)
            nxt=lines[i+1] if i+1<len(lines) else None
            separate=(nxt and re.fullmatch(r'\(\s*\d+[a-z]?\s*\)',nxt['text'].strip())
                      and same_baseline(line['bbox'],nxt['bbox']) and nxt['bbox'][0]>=line['bbox'][2]
                      and not any(line['bbox'][2]<x<nxt['bbox'][0] for x in page['column_gutters']))
            if operator and (runs or inline or separate):
                eq={'line_id':line['id'],'bbox':line['bbox'],'text':text}
                if runs:eq['runs']=runs
                if separate:eq.update(number=nxt['text'].strip(),number_line_id=nxt['id'])
                elif inline:eq.update(number=inline.group().strip(),number_line_id=line['id'])
                equations.append(eq)
            if line['role']!='text':
                continue
            block=line.get('source_block')
            if (not paragraphs or block is None or paragraphs[-1]['block']!=block or
                    paragraphs[-1]['last_pos']!=i-1 or paragraphs[-1]['section_path']!=line['section_path']):
                paragraphs.append({'id':f"p{page['page']}-para{len(paragraphs)+1}",'block':block,'line_ids':[],'boxes':[],
                                   'section_path':line['section_path'],'text_lines':[]})
            p=paragraphs[-1];p['line_ids'].append(line['id']);p['boxes'].append(line['bbox']);p['last_pos']=i;p['text_lines'].append(line['text'])
        for p in paragraphs:
            p['bbox']=rect(p.pop('boxes'));p.pop('last_pos');p['text']='\n'.join(p.pop('text_lines'))
        page['paragraphs']=paragraphs;page['equation_candidates']=equations
    doc['sections']=sections


def as_html(doc):
    parts=['<!doctype html><meta charset="utf-8"><title>PDF evidence</title>',
           '<style>body{max-width:76ch;margin:2em auto;font:16px/1.5 sans-serif}table{border-collapse:collapse}td{border:1px solid #888;padding:.3em}aside,small{color:#555}p{margin:.22em 0}</style>',
           '<h1>'+escape(doc['source'])+'</h1>']
    for page in doc['pages']:
        parts.append(f"<h2>PDF page {page['page']}</h2>")
        tables={t['id']:t for t in page['tables']}
        for l in page['lines']:
            identity=escape(l['id'],quote=True); pos=escape(str(l['bbox']),quote=True)
            if l['id'] in tables:
                t=tables[l['id']];parts.append(f'<table id="{identity}"><caption>{identity}</caption>')
                covered=set()
                for ri,row in enumerate(t['rows']):
                    parts.append('<tr>')
                    for ci,cell in enumerate(row):
                        if cell is None:
                            if (ri,ci) not in covered:parts.append('<td>∅</td>')
                            continue
                        covered.update((r,c) for r in range(ri,ri+cell.get('rowspan',1)) for c in range(ci,ci+cell.get('colspan',1)))
                        cell_text=runs_html(cell)
                        parts.append(f'<td rowspan="{cell.get("rowspan",1)}" colspan="{cell.get("colspan",1)}" title="{escape(str(cell["bbox"]))}">{cell_text}</td>')
                    parts.append('</tr>')
                parts.append('</table>');continue
            tag={'heading':'h3','running_footer':'aside','running_header':'aside','footnote_candidate':'aside'}.get(l['role'],'p')
            body=runs_html(l)
            parts.append(f'<{tag} id="{identity}" title="{identity} {pos}">{body}</{tag}>')
    return '\n'.join(parts)


def runs_html(item):
    fragments=[]
    for r in item.get('script_runs',[]):
        text=escape(r['text']);tag={'super':'sup','sub':'sub'}.get(r['position'])
        fragments.append(f'<{tag}>{text}</{tag}>' if tag else text)
    return ''.join(fragments) if fragments else escape(item['text'])
