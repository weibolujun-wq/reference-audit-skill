"""Recover ruled grids and tables with horizontal rules plus numeric column anchors."""
from collections import Counter
from statistics import median
import re
from layout import center, rect, row_bands
from table_links import is_caption
from header_groups import enriched_table

NUMBER = re.compile(r'^(?:[−–—-]|[+−-]?\d[\d.,/%±:eE+()−–-]*[%*†‡kKmM]?)$')


def overlaps(a, b):
    dx = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    dy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    return dx*dy / max(1, min((a[2]-a[0])*(a[3]-a[1]), (b[2]-b[0])*(b[3]-b[1])))


def number_table(words, box):
    x0, y0, x1, y1 = box
    selected = [w for w in words if x0-1 <= center(w['bbox'])[0] <= x1+1 and y0 <= center(w['bbox'])[1] <= y1]
    if len(selected) < 6:
        return None
    height = median(max(1, w['bbox'][3]-w['bbox'][1]) for w in selected)
    rows = row_bands(selected, max(2, height*.4))
    numeric_rows = []
    for i, row in enumerate(rows):
        values = [w for w in row if NUMBER.fullmatch(w['text'])]
        if len(values) >= 2 and len(values) < len(row):
            numeric_rows.append((i, values))
    if len(numeric_rows) < 2:
        return None
    count = Counter(len(values) for _, values in numeric_rows).most_common(1)[0][0]
    sample = [values for _, values in numeric_rows if len(values)==count]
    if len(sample) < 2:
        return None
    anchors = [median(center(v[j]['bbox'])[0] for v in sample) for j in range(count)]
    distances = [b-a for a,b in zip(anchors, anchors[1:])]
    if min(distances) < height*.8:
        return None
    if any(abs(center(v[j]['bbox'])[0]-a) > max(4,min(distances)*.33) for v in sample for j,a in enumerate(anchors)):
        return None
    first = min(v[0]['bbox'][0] for v in sample)
    cuts = [first-max(1,height*.18)] + [(a+b)/2 for a,b in zip(anchors,anchors[1:])]
    from bisect import bisect_right
    grid = []
    for row in rows:
        groups = [[] for _ in range(count+1)]
        for word in row:
            groups[bisect_right(cuts,center(word['bbox'])[0])].append(word)
        grid.append([{'text':' '.join(w['text'] for w in group), 'bbox':rect(w['bbox'] for w in group)} if group else None for group in groups])
    return {'bbox':list(box),'method':'horizontal_rules_numeric_alignment','rows':grid,
            'review':'Inferred columns. Check spanning headers, group labels, and wrapped labels against original page.'}


def caption_lines(lines):
    return [line for line in lines if is_caption(line['text'])]


def nearby_caption(table_box, captions):
    left,top,right,bottom=table_box
    options=[]
    for line in captions:
        x0,y0,x1,y1=line['bbox']
        share=max(0,min(right,x1)-max(left,x0))
        if share < .45 * min(right-left,x1-x0): continue
        gap=max(0,top-y1,y0-bottom)
        if gap<60:
            options.append((gap,line))
    return min(options,key=lambda item:item[0])[1] if options else None


def extract_tables(page, words, lines):
    captions=caption_lines(lines)
    tables = []
    if hasattr(page, 'find_tables'):
        for t in page.find_tables(strategy='lines_strict').tables:
            if t.row_count < 2 or t.col_count < 2:
                continue
            values = t.extract()
            populated=[sum(bool(v and v.strip()) for v in row) for row in values]
            if sum(v >= 2 for v in populated)<2: continue
            if sum(populated)<.45*t.row_count*t.col_count and not nearby_caption(t.bbox,captions): continue
            rows = [[{'text': values[r][c] or '', 'bbox':[round(x,2) for x in box]} if box else None
                     for c,box in enumerate(row.cells)] for r,row in enumerate(t.rows)]
            tables.append({'bbox':[round(v,2) for v in t.bbox], 'method':'vector_grid','rows':rows,
                           'review':'A null slot has no independent cell geometry. Inspect adjacent spanning cell before assigning a value.'})
    segments = []
    for path in page.get_drawings():
        for item in path['items']:
            if item[0] == 'l':
                a,b = item[1:3]
                if abs(a.y-b.y)<1.2 and abs(b.x-a.x)>48:
                    segments.append((round(min(a.x,b.x),1),round(max(a.x,b.x),1),round((a.y+b.y)/2,1)))
            elif item[0]=='re':
                r=item[1]
                if r.width>48 and r.height<2:
                    segments.append((round(r.x0,1),round(r.x1,1),round((r.y0+r.y1)/2,1)))
    families = {}
    for left,right,y in sorted(segments):
        key = next((k for k in families if abs(k[0]-left)<=2 and abs(k[1]-right)<=2),(left,right))
        families.setdefault(key,set()).add(y)
    for (left,right), levels in families.items():
        runs = []
        for y in sorted(levels):
            between = runs and any(runs[-1][-1] < center(c['bbox'])[1] < y and
                                    left-15 <= c['bbox'][0] <= right-10 for c in captions)
            if not runs or y-runs[-1][-1] > 95 or between:
                runs.append([])
            runs[-1].append(y)
        for run in runs:
            if len(run)<3: continue
            box = [left,run[0],right,run[-1]]
            if any(overlaps(box,t['bbox'])>.6 for t in tables): continue
            fitted = number_table(words,box)
            if fitted: tables.append(fitted)
    for t in tables:
        if t['method']=='horizontal_rules_numeric_alignment': enriched_table(t,segments,lines)
        cap=nearby_caption(t['bbox'],captions)
        if cap: t['caption_candidate']={'text':cap['text'],'bbox':cap['bbox']}
    return sorted(tables,key=lambda t:(t['bbox'][1],t['bbox'][0]))


def caption_numeric_tables(words, lines, width):
    """For pages without vector paths, infer only repeated numeric rows near a table caption."""
    tables=[]
    for cap in caption_lines(lines):
        x0,y0,x1,y1=cap['bbox']
        middle=width/2
        if x0<middle-10 and x1>middle+10:
            left,right=0,width
        elif x0>=middle-5:
            left,right=middle,width
        else:
            left,right=0,middle
        candidates=[]
        for above in (True,False):
            pool=[w for w in words if left<=center(w['bbox'])[0]<=right and
                  (0<y0-center(w['bbox'])[1]<180 if above else 0<center(w['bbox'])[1]-y1<180)]
            if len(pool)<6: continue
            height=median(max(1,w['bbox'][3]-w['bbox'][1]) for w in pool)
            rows=row_bands(pool,max(2,height*.38))
            datarows=[i for i,row in enumerate(rows) if sum(bool(NUMBER.fullmatch(w['text'])) for w in row)>=2 and
                      any(not NUMBER.fullmatch(w['text']) for w in row)]
            if len(datarows)<2: continue
            runs=[]
            for i in datarows:
                if not runs or i>runs[-1][-1]+2: runs.append([])
                runs[-1].append(i)
            for run in runs:
                if len(run)<2: continue
                first,last=run[0],run[-1]
                if above and len(rows)-1-last>1: continue
                if not above and first>3: continue
                while first>0 and run[0]-first<2:
                    prev=rows[first-1]
                    if len(prev)<2 or len(prev)>16: break
                    if center(rows[first][0]['bbox'])[1]-center(prev[0]['bbox'])[1]>height*2.3: break
                    first-=1
                selected=[w for row in rows[first:last+1] for w in row]
                box=rect(w['bbox'] for w in selected)
                gap=max(0,y0-box[3],box[1]-y1)
                if gap>45: continue
                result=number_table(selected,box)
                if result:
                    result.update(method='caption_numeric_alignment',
                                  caption_candidate={'text':cap['text'],'bbox':cap['bbox']})
                    candidates.append((gap,result))
        if candidates:
            t=min(candidates,key=lambda pair:pair[0])[1]
            if not any(overlaps(t['bbox'],old['bbox'])>.65 for old in tables): tables.append(t)
    return tables
