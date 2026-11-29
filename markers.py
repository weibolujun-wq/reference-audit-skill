"""Distinguish citation candidates from common Markdown literals without changing offsets."""
import re

FENCE=re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
INLINE=re.compile(r"(?P<ticks>`+)(?!`)[^\n]*?(?<!`)(?P=ticks)(?!`)|\$\$[\s\S]*?\$\$|(?<!\\)\$(?:\\.|[^$\n])+?\$|!?\[[^\]\n]*\]\([^\n)]*\)")

def protected(text):
    spans=[]
    front=re.match(r"\A---[ \t]*\r?\n[\s\S]*?\n(?:---|\.\.\.)[ \t]*(?:\r?\n|$)",text)
    if front: spans.append(front.span())
    start=None
    closing=""
    offset=0
    for line in text.splitlines(keepends=True):
        match=FENCE.match(line.rstrip("\r\n"))
        if match and start is None:
            start=offset
            closing=match[1]
        elif match and match[1].startswith(closing) and not match[2].strip():
            spans.append((start,offset+len(line)))
            start=None
        offset+=len(line)
    if start is not None:spans.append((start,len(text)))
    spans.extend(m.span() for m in INLINE.finditer(text))
    return sorted(spans)

def overlaps(start,end,spans):
    return any(a<end and start<b for a,b in spans)
