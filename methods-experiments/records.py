"""Resolve evidence against local material, without executing supplied files."""
import hashlib
import json
from pathlib import Path

def pointer(doc, path):
    if path == "":
        return doc
    if not path.startswith("/"):
        raise ValueError("Expected a JSON pointer")
    for part in path[1:].split("/"):
        key = part.replace("~1", "/").replace("~0", "~")
        if isinstance(doc,list):
            if not key.isdigit() or (len(key)>1 and key[0]=="0"):
                raise ValueError("Invalid array index")
            doc=doc[int(key)]
        else:
            doc=doc[key]
    return doc

def display(value):
    return value if isinstance(value,str) else json.dumps(value,ensure_ascii=False,sort_keys=True)

def resolve(root,source,locator):
    path=root/source["file"]
    raw=path.read_bytes()
    content=raw.decode("utf-8-sig")
    digest=hashlib.sha256(raw).hexdigest()
    if source.get("sha256",digest)!=digest:
        raise ValueError("Input hash changed")
    if "pointer" in locator:
        doc=json.loads(content)
        value=pointer(doc,locator["pointer"])
    else:
        lines=content.splitlines()
        start,end=locator["lines"]
        if not 1<=start<=end<=len(lines):raise ValueError("Line range outside file")
        excerpt="\n".join(lines[start-1:end])
        value=locator["quote"]
        if not value.strip() or value not in excerpt:raise ValueError("Quotation absent from lines")
    if value is None or value=="":raise ValueError("Missing value at locator")
    return dict(value=display(value),file=source["file"],sha256=digest,locator=locator)

def scope_check(root,source,fact,locator):
    """A scoped source manifest must describe one run/phase or use per-row fields."""
    for axis in ("run","phase"):
        declared=source.get(axis)
        if axis+"_field" in source:
            parent=locator.get("pointer","").rpartition("/")[0]
            row=pointer(json.loads((root/source["file"]).read_text(encoding="utf-8-sig")),parent)
            declared=row[source[axis+"_field"]]
        if declared!=fact[axis]:
            raise ValueError(f"{axis} mismatch: source={declared}, requested={fact[axis]}")
