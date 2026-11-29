from records import resolve,scope_check

def collect(root,sources,facts):
    ledger={};issues=[]
    for fact in facts:
        key=fact["id"]
        if key in ledger:raise ValueError("Duplicate fact id: "+key)
        item=dict(fact,observations=[],value=None)
        ledger[key]=item
        for link in fact["links"]:
            try:
                source=sources[link["source"]]
                scope_check(root,source,fact,link["at"])
                observation=resolve(root,source,link["at"])
                item["observations"].append(dict(observation,source=link["source"],kind=source["kind"]))
            except (KeyError,ValueError,IndexError,OSError,TypeError) as exc:
                issues.append(dict(fact=key,source=link["source"],reason=str(exc)))
        # Only observations matching the declared evidentiary purpose can supply a value.
        eligible=[o for o in item["observations"] if o["kind"] in fact["accept"]]
        values={o["value"] for o in eligible}
        if len(values)==1:
            item["value"]=eligible[0]["value"]
        else:
            why="conflicting observations" if values else "no eligible evidence"
            issues.append(dict(fact=key,reason=why,question=fact.get("question") or f"请确认 {fact['run']} / {fact['phase']} 的 {fact['name']} 及来源。"))
    return ledger,issues
