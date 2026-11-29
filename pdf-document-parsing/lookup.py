"""Read bounded slices of the index. IDs are reusable in inspect_anchor.py."""
import argparse
import json
import re
import unicodedata
from pathlib import Path
from evidence_tools import display


def compact(obj):
    return {k: obj[k] for k in ('id', 'bbox', 'role', 'section_path', 'glyph_review', 'min_word_confidence') if k in obj}


def matching(doc, query, selected):
    def normalize(s):
        return ' '.join(unicodedata.normalize('NFKC',s).casefold().split())
    query = normalize(query)
    for page in selected:
        line_map = {l['id']: l for l in page['lines']}
        for item in page['paragraphs']:
            text = ' '.join(display(line_map[k]) for k in item['line_ids'])
            raw=item['text']
            # Keep both readings of a line-end hyphen: discretionary and lexical.
            forms=[raw,text]
            for replacement in ('','-'):
                forms.append(re.sub(r'(?<=\w)[-\u00ad]\s*\n\s*(?=\w)',replacement,raw))
            if any(query in normalize(form) for form in forms):
                yield dict(compact(item), page=page['page'], text=text, line_ids=item['line_ids'])
        for l in page['lines']:
            if l['role'] not in ('table', 'text') and query in normalize(l['text']):
                yield dict(compact(l), page=page['page'], text=display(l))
        for t in page['tables']:
            for ri, row in enumerate(t['rows'], 1):
                values = [display(c) if c else None for c in row]
                if query in normalize(' '.join(v or '' for v in values)):
                    yield {'id': t['id'], 'page':page['page'], 'row':ri, 'values':values,
                           'cell_boxes':[c['bbox'] if c else None for c in row]}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('index', type=Path)
    ap.add_argument('action', choices=['overview', 'find', 'page', 'table', 'equations', 'captions'])
    ap.add_argument('value', nargs='?', default='')
    ap.add_argument('--page', type=int)
    ap.add_argument('--limit', type=int, default=40)
    args = ap.parse_args()
    doc = json.loads(args.index.read_bytes())
    if args.limit < 1: ap.error('limit must be positive')
    selected = [p for p in doc['pages'] if args.page is None or p['page'] == args.page]
    if args.page is not None and not selected: ap.error('Page not in index')
    if args.action == 'overview':
        items = [{'front_matter': doc.get('front_matter'), 'pdf_metadata': doc.get('pdf_metadata'),
                  'sections': [s for s in doc.get('sections',[]) if args.page is None or s['page']==args.page]}]
        items += [{'page': p['page'], 'pdf_label': p.get('pdf_page_label'), 'gutters': p['column_gutters'],
                   'tables': [t['id'] for t in p['tables']], 'captions': [c['id'] for c in p['captions']],
                   'equations': [e['line_id'] for e in p['equation_candidates']], 'issues':p['issues']} for p in selected]
    elif args.action == 'table':
        items = [dict(t, page=p['page']) for p in selected for t in p['tables'] if t['id']==args.value]
        if not items: ap.error('Unknown table ID')
        for t in items:
            t['source_line_ids'] = [l['id'] for l in t.pop('source_lines')]
            for r in t['rows']:
                for c in r:
                    if c:
                        c['transcription'] = display(c)
                        c.pop('spans', None)
    elif args.action == 'page':
        if args.page is None: ap.error('Use --page N')
        items = [dict(compact(l), text=display(l)) for l in selected[0]['lines']]
    elif args.action == 'find':
        if not args.value.strip(): ap.error('Pass a search term')
        items = list(matching(doc, args.value, selected))
    else:
        field = {'equations':'equation_candidates','captions':'captions'}[args.action]
        items = [dict(e, page=p['page']) for p in selected for e in p[field]]
    print(json.dumps({'source':doc['source'], 'sha256':doc['sha256'], 'status':doc['status'],
                      'matched':len(items), 'returned':min(len(items), args.limit),
                      'items':items[:args.limit]}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
