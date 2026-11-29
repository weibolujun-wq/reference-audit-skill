"""Resolve explicit continuation captions without merging page-local evidence."""
import re
import unicodedata
from collections import defaultdict

LABEL = re.compile(r'^(?P<label>table|续\s*表|表)\s*(?P<number>[a-z]?\d+(?:\.\d+)*)(?P<tail>.*)$', re.I)
CONTINUED = re.compile(r'^(?:[.:,;—–-]\s*)?(?:\(\s*(?:continued|cont\.?|续(?:表)?)\s*\)|continued\b|cont\.(?:\s|$))', re.I)


def caption_identity(text):
    text = unicodedata.normalize('NFKC', text).strip()
    match = LABEL.fullmatch(text)
    if not match:
        return None
    number = match['number'].upper()
    tail = match['tail'].strip()
    if CONTINUED.match(tail):
        return number, True
    if not tail or tail[0] in ':.,;—–-':
        return number, match['label'].startswith('续')
    return None


def is_caption(text):
    return caption_identity(text) is not None


def by_caption_number(page):
    groups = defaultdict(list)
    for table in page['tables']:
        caption = (table.get('caption_candidate') or {}).get('text', '')
        parsed = caption_identity(caption)
        if parsed:
            number, continued = parsed
            groups[number].append((table, continued))
    return groups


def header(table):
    rows = table.get('rows') or []
    if not rows or not rows[0]:
        return ()
    # Preserve unit case, signs, and symbols. Empty slots may indicate a spanning header.
    cells = tuple(' '.join((cell or {}).get('text', '').split()) for cell in rows[0])
    return cells if all(cells) else ()


def link_continuations(pages):
    """Add reciprocal links only for a uniquely identified, compatible pair."""
    for previous, current in zip(pages, pages[1:]):
        if current['page'] != previous['page'] + 1:
            continue
        earlier = by_caption_number(previous)
        later = by_caption_number(current)
        for number in earlier.keys() & later.keys():
            if len(earlier[number]) != 1 or len(later[number]) != 1:
                continue
            original, _ = earlier[number][0]
            fragment, continued = later[number][0]
            labels = header(original)
            if continued and labels and labels == header(fragment):
                original['continues_to'] = fragment['id']
                fragment['continued_from'] = original['id']
