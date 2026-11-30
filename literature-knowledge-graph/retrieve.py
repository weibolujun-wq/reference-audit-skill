"""Retrieve source-qualified native paragraph evidence and candidate acronym definitions."""
import argparse
import math
import re
from collections import Counter
from pathlib import Path
from kg import read, write

WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9/-]*|[\u3400-\u9fff]")
ABBR = re.compile(r"\(([A-Z][A-Z0-9-]{1,8})\)")
STOP = set("the this that who what where which in of does from are by and with for to on how is a an has its".split())


def terms(text):
    return {t.lower() for t in WORD.findall(text) if t.lower() not in STOP}


def definitions(text):
    for hit in ABBR.finditer(text):
        short = hit[1].replace("-","")
        words = list(re.finditer(r"[A-Za-z0-9-]+",text[:hit.start()]))
        if len(words)<len(short):
            continue
        tail = words[-len(short):]
        if "".join(t[0][0].upper() for t in tail)!=short:
            continue
        full=text[tail[0].start():tail[-1].end()]
        if not re.fullmatch(r"[A-Za-z0-9-]+(?:\s+[A-Za-z0-9-]+)*",full):
            continue
        yield dict(label=full,alias=hit[1],start=tail[0].start(),end=hit.end(),
                   quote=text[tail[0].start():hit.end()])


def retrieve(job_path, question, limit):
    job=read(job_path)
    needles=terms(question)
    results=[]
    for item in job["papers"]:
        ix=read(job_path.parent/item["file"])
        blocks=ix["blocks"]
        vocabulary=[terms(b["text"]) for b in blocks]
        document_frequency=Counter(t for tokens in vocabulary for t in tokens)
        hits=[]
        candidates=[]
        for block,tokens in zip(blocks,vocabulary):
            location=dict(source_id=ix["source_id"],paragraph_id=block.get("paragraph_id"),
                          source_path=block["source_path"],section=block.get("section_hint",""))
            found=needles & tokens
            if found:
                score=sum(math.log1p(len(blocks)/document_frequency[t]) for t in sorted(found))
                hits.append(dict(**location,score=round(score,4),matched=sorted(found),text=block["text"]))
            for definition in definitions(block["text"]):
                candidates.append(dict(**location,**definition))
        hits.sort(key=lambda x:-x["score"])
        results.append(dict(source_id=ix["source_id"],doi=ix["metadata"].get("doi"),matched_paragraphs=len(hits),
                            passages=hits[:limit],definitions=candidates[:limit]))
    return results


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job",type=Path)
    parser.add_argument("question")
    parser.add_argument("out",type=Path)
    parser.add_argument("--limit",type=int,default=6,choices=range(1,101))
    args=parser.parse_args()
    write(args.out,retrieve(args.job,args.question,args.limit))
