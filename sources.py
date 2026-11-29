"""Create a review queue with offsets into supplied source texts."""
import json
from pathlib import Path
from cite import digest, load
from find_evidence import search

def evidence_queue(manifest, occurrences, ids):
    config=json.loads(manifest.read_bytes())
    docs={}
    errors=[]
    for key, entry in config.items():
        if key not in ids: raise ValueError("Source manifest references unknown key: "+key)
        path=(manifest.parent/entry["file"]).resolve()
        try:
            text=load(path)
            docs[key]=(path,text,digest(path))
        except (OSError,UnicodeError) as error:
            errors.append({"key":key,"reason":str(error)})
    cache={}
    queue=[]
    for a,claim in occurrences:
        item={"start":a["start"],"original":a["original"],"claim_or_context":claim,"candidates":[]}
        for link in a["links"]:
            key=link["key"]
            if link.get("support","unassessed")!="unassessed" or key not in docs or not claim: continue
            path,text,sha=docs[key]
            pair=(key,claim)
            if pair not in cache:
                offsets=[0]
                for raw in text.splitlines(keepends=True): offsets.append(offsets[-1]+len(raw))
                candidates=[]
                for hit in search(text,claim,2):
                    start=offsets[hit["line"]-1]
                    quote=hit["quote"]
                    if not text.startswith(quote,start): continue
                    candidates.append(dict(key=key,source_id=key,source_file=path.name,source_sha256=sha,
                                           line=hit["line"],quote=quote,quote_start=start,quote_end=start+len(quote),
                                           retrieval_score=hit["retrieval_score"],status="candidate_only"))
                cache[pair]=candidates
            item["candidates"].extend(cache[pair])
        queue.append(item)
    return {"occurrences":queue,"source_errors":errors}
