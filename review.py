"""Resolve a reviewer's exact-claim decisions to manuscript offsets."""
import re

def locate(body, item):
    claim = item["claim"]
    action = item["action"]
    marker = item.get("original","")
    if not claim.strip() or action == "insert" and marker:
        raise ValueError("Provide the verbatim claim and the marker being edited (empty for insertion)")
    pattern = re.escape(claim) + (r"(?:[ \t]*\n)?[ \t]*(" + re.escape(marker) + ")" if marker else "()")
    matches = list(re.finditer(pattern,body))
    occurrence = item.get("occurrence")
    if occurrence is None and len(matches) == 1:
        occurrence = 1
    if type(occurrence) is not int or not 1 <= occurrence <= len(matches):
        raise ValueError("Claim missing or ambiguous; provide adjacent wording or a 1-based occurrence: "+claim)
    start, end = matches[occurrence-1].span(1)
    return dict(item, start=start, end=end, original=marker)
