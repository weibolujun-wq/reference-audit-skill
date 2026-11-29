"""Order horizontal text and identify repeated margins in PDF point coordinates."""
import re
from collections import Counter
from statistics import median
from unicodedata import normalize


def rect(boxes):
    boxes = list(boxes)
    return [round(op(b[i] for b in boxes), 2) for i, op in enumerate((min, min, max, max))]


def center(box):
    return ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)


def row_bands(items, tolerance):
    """Group by baseline proximity; retain x order inside each physical row."""
    rows = []
    for item in sorted(items, key=lambda item: (center(item['bbox'])[1], item['bbox'][0])):
        cy = center(item['bbox'])[1]
        if not rows or cy - rows[-1][0] > tolerance:
            rows.append((cy, []))
        rows[-1][1].append(item)
    return [sorted(items, key=lambda item: item['bbox'][0]) for _, items in rows]


def reading_order(lines, width):
    if len(lines) < 5:
        return sorted(lines, key=lambda l: (l['bbox'][1], l['bbox'][0])), None
    height = median(max(1, l['bbox'][3] - l['bbox'][1]) for l in lines)
    best_score, gutter = 0, None
    for fraction in range(29, 72):
        mid = width * fraction / 100
        left = [l for l in lines if l['bbox'][2] < mid - 1]
        right = [l for l in lines if l['bbox'][0] > mid + 1]
        lrows = {int(center(l['bbox'])[1] / max(4, height * 1.3)) for l in left}
        rrows = {int(center(l['bbox'])[1] / max(4, height * 1.3)) for l in right}
        paired = len(lrows & rrows)
        if paired < 3:
            continue
        crossing = len(lines) - len(left) - len(right)
        score = 3 * paired + min(len(left), len(right)) - 1.25 * crossing - abs(50-fraction) / 25
        if score > best_score:
            best_score, gutter = score, mid
    if gutter is None:
        return [v for r in row_bands(lines, height * .33) for v in r], None
    anchors = [l for l in lines if l['bbox'][0] < gutter - 1 and l['bbox'][2] > gutter + 1]
    anchors.sort(key=lambda l: center(l['bbox'])[1])
    rest = [l for l in lines if l not in anchors]
    bands = [[] for _ in range(len(anchors)+1)]
    from bisect import bisect_right
    stops = [center(l['bbox'])[1] for l in anchors]
    for l in rest:
        bands[bisect_right(stops, center(l['bbox'])[1])].append(l)
    ordered = []
    for i, band in enumerate(bands):
        for side in (True, False):
            side_lines = [l for l in band if (center(l['bbox'])[0] < gutter) == side]
            for row in row_bands(side_lines, max(1.5, height * .33)):
                ordered.extend(row)
        if i < len(anchors):
            ordered.append(anchors[i])
    return ordered, round(gutter, 2)


def margin_key(line, height):
    y = center(line['bbox'])[1] / height
    if .085 < y < .91:
        return None
    text = re.sub(r'\d+', '#', normalize('NFKC', line['text']).strip().casefold())
    return ('top' if y < .1 else 'bottom', text)


def annotate(pages):
    counts = Counter()
    for page in pages:
        counts.update({k for l in page['lines'] if (k := margin_key(l, page['height']))})
    for page in pages:
        for line in page['lines']:
            key = margin_key(line, page['height'])
            s = line['text'].strip()
            if line['id'] in {t['id'] for t in page['tables']}:
                line['role']='table'
            elif key and (counts[key] >= max(2, (len(pages)+2)//3) or re.fullmatch(r'[-– ]*\d{1,5}[-– ]*', s)):
                line['role'] = 'running_header' if key[0] == 'top' else 'running_footer'
            elif re.match(r'^(?:(?:fig(?:ure)?\.?|table)\s*[\dIVX]+\s*[:.：]|[图表]\s*\d+\s*[:：.])', s, re.I):
                line['role'] = 'caption'
            elif re.fullmatch(r'(abstract|references|bibliography|acknowledg[e]?ments|摘要|参考文献)', s, re.I):
                line['role'] = 'heading'
            elif len(s) < 100 and re.match(r'^\d+(?:\.\d+)*\.?\s+[^\d\W]', s) and line.get('bold'):
                line['role'] = 'heading'
            else:
                line['role'] = 'text'


def three_column_order(lines, width):
    """Only activate when multiple occupied baselines have three separated prose lanes."""
    from bisect import bisect_right
    qualifying = [l for l in lines if .12*width < l['bbox'][2]-l['bbox'][0] < .36*width
                  and (len(l['text'].split()) >= 3 or len(re.findall(r'[\u3400-\u9fff]',l['text'])) >= 7)
                  and 'direction' not in l]
    if len(qualifying)<12:
        return None
    height=median(l['bbox'][3]-l['bbox'][1] for l in qualifying)
    triples=[]
    for row in row_bands(qualifying,max(2,height*.55)):
        if len(row)!=3: continue
        a,b,c=(l['bbox'] for l in row)
        gaps=[(a[2],b[0]),(b[2],c[0])]
        if all(end-start>width*.012 for start,end in gaps):
            triples.append(gaps)
    if len(triples)<4: return None
    cuts=[]
    for i in range(2):
        starts=sorted(g[i][0] for g in triples); ends=sorted(g[i][1] for g in triples)
        lo=starts[int(.8*(len(starts)-1))]; hi=ends[int(.2*(len(ends)-1))]
        if hi-lo<width*.01: return None
        cuts.append((lo+hi)/2)
    if cuts[1]-cuts[0]<.17*width: return None
    spanning=[]; remaining=[]
    for line in lines:
        box=line['bbox']
        hits=sum(box[0]<x<box[2] for x in cuts)
        if hits==1 and box[2]-box[0]>.36*width:
            return None  # a two-column inset needs a layout-specific review
        (spanning if hits==2 else remaining).append(line)
    spanning.sort(key=lambda l:center(l['bbox'])[1])
    stops=[center(l['bbox'])[1] for l in spanning]
    bands=[[[],[],[]] for _ in range(len(stops)+1)]
    for line in remaining:
        x,y=center(line['bbox'])
        bands[bisect_right(stops,y)][bisect_right(cuts,x)].append(line)
    ordered=[]
    for i,cols in enumerate(bands):
        for col in cols:
            ordered.extend(v for row in row_bands(col,max(1.5,height*.33)) for v in row)
        if i<len(spanning): ordered.append(spanning[i])
    return ordered,[round(x,2) for x in cuts]
