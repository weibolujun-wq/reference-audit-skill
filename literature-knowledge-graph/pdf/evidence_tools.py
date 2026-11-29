"""Compact transcriptions and source-linked indices for case-level retrieval."""
import re
from statistics import median


def display(item):
    runs = item.get('script_runs', [])
    return ''.join({'super': '^', 'sub': '_'}.get(r['position'], '') + r['text'] for r in runs) if runs else item['text']


def anchor(line):
    return {k: line[k] for k in ('id', 'bbox', 'text')}


def front_matter(doc):
    page = next((p for p in doc['pages'] if p['page'] == 1), None)
    if page is None:
        return {'review': 'Physical page 1 outside indexed range'}
    lines = page['lines']
    body = [l['font_size'] for l in lines if len(l['text']) >= 24 and l.get('font_size')]
    typical = median(body) if body else None
    early = [l for l in lines if l['bbox'][1] < page['height'] * .44
             and l.get('role') == 'text' and l.get('font_size') and not l.get('direction')
             and not re.match(r'^(?:arxiv\s*:|doi\s*:|https?://)', l['text'].strip(), re.I) and len(l['text'].strip()) >= 7]
    titles = []
    if early and typical:
        maximum = max(l['font_size'] for l in early)
        if maximum > typical * 1.15:
            titles = [l for l in early if l['font_size'] >= maximum * .96]
    if not titles:
        return {'title_candidates': [], 'review': 'Check first page and PDF metadata separately'}
    end = max(l['bbox'][3] for l in titles)
    candidates = []
    for l in sorted(lines, key=lambda line: (line['bbox'][1], line['bbox'][0])):
        y = l['bbox'][1]
        if y < end - 1:
            continue
        if y > min(page['height']*.54, end + page['height']*.22) or l['role'] == 'heading':
            break
        if l['role'] == 'text' and len(candidates) < 30:
            candidates.append(anchor(l))
    return {'title_candidates': [anchor(l) for l in titles],
            'byline_region_candidates': candidates,
            'review': 'Inspect byline region for author/affiliation markers and order; it may include other front matter.'}


def other_elements(doc):
    doc['front_matter'] = front_matter(doc)
    for page in doc['pages']:
        lines = page['lines']
        page['captions'] = []
        for i, line in enumerate(lines):
            if line['role'] != 'caption':
                continue
            block = line.get('source_block')
            chain = [line]
            for following in lines[i+1:]:
                if block is None or following.get('source_block') != block or following['role'] != 'text':
                    break
                chain.append(following)
            page['captions'].append({'id': line['id'], 'line_ids': [l['id'] for l in chain],
                                     'text': '\n'.join(l['text'] for l in chain),
                                     'bbox': [min(l['bbox'][0] for l in chain), min(l['bbox'][1] for l in chain),
                                              max(l['bbox'][2] for l in chain), max(l['bbox'][3] for l in chain)]})
        suspected = []
        records = lines + [l for t in page['tables'] for l in t['source_lines']]
        for line in records:
            if any(c in line['text'] for c in ('\ufffd', '\x00')) or re.search(r'\dþ\d|(?<=[A-Za-z])\s+¼\s+(?=[+−-]?\d)', line['text']):
                line['glyph_review'] = 'Possible font mapping error; compare original glyph image'
                suspected.append(line['id'])
        if suspected:
            page['issues'].append('Check original glyphs at ' + ', '.join(suspected))
