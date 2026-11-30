"""Independently replay published graph quotations against organizer JSON or JATS."""
import argparse
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from kg import read, write
from native import digest


def check(source_dir, graph_dir):
    graph = read(graph_dir / "graph.json")
    problems = []
    counts = {"nodes": 0, "edges": 0, "quotations": 0}
    cache = {}
    for kind in ("nodes", "edges"):
        for item in graph[kind].values():
            doc = graph["documents"][item["document"]]
            if doc.get("locator_type") != "paragraph":
                continue
            counts[kind] += 1
            try:
                path = source_dir / doc["file"]
                if path not in cache:
                    raw = path.read_bytes()
                    if path.suffix.lower() == ".xml":
                        tree = ET.fromstring(raw)
                        for tag in tree.iter():
                            tag.tag = tag.tag.rsplit("}", 1)[-1]
                        content = tree
                    else:
                        content = json.loads(raw)
                    cache[path] = digest(raw), content
                sha, content = cache[path]
                if sha != doc["file_sha256"]:
                    raise ValueError("Material bytes changed")
                if item.get("source_id") != doc["source_id"] or not item["evidence"]:
                    raise ValueError("Missing source link or evidence")
                for ev in item["evidence"]:
                    if ev.get("source_id") != doc["source_id"] or ev["page"] is not None:
                        raise ValueError("Source or coordinate system mismatch")
                    loc = ev["source_path"]
                    pid = ev["paragraph_id"]
                    if isinstance(content, ET.Element):
                        if content.tag != "article":
                            raise ValueError("Review non-article wrapper")
                        tag = content.find("." + loc.removeprefix("/article"))
                        if tag is None or pid != (tag.get("id") or tag.get("{http://www.w3.org/XML/1998/namespace}id")):
                            raise ValueError("Publisher XML locator mismatch")
                        text = " ".join("".join(tag.itertext()).split())
                    else:
                        import re
                        obj = content
                        for key, index in re.findall(r"\.([^.\[]+)|\[(\d+)\]", loc):
                            obj = obj[key] if key else obj[int(index)]
                        native_id = next((obj[k] for k in ("paragraph_id","jats_id","pid","id") if k in obj), None)
                        if str(native_id) != pid:
                            raise ValueError("Organizer paragraph ID mismatch")
                        origin = next((obj[k] for k in ("source_id","paper_id","document_id") if k in obj), None)
                        if origin is not None and str(origin) != doc["source_id"]:
                            raise ValueError("Wrong paragraph owner")
                        text = next(obj[k] for k in ("text","paragraph_text","content","paragraph","text_en","full_text") if isinstance(obj.get(k), str))
                    if not ev["quote"] or text[ev["start"]:ev["end"]] != ev["quote"]:
                        raise ValueError("Quoted slice differs from original")
                    counts["quotations"] += 1
            except (KeyError, ValueError, OSError, TypeError, IndexError, StopIteration, ET.ParseError) as exc:
                problems.append(dict(item=item["id"], issue=str(exc)))
    return dict(status="pass" if counts["quotations"] and not problems else "review",
                checked=counts, issues=problems,
                scope="Native organizer material. Semantic entailment and PDF table extraction require separate review.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("graph_dir", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    report = check(args.source_dir, args.graph_dir)
    write(args.report, report)
    print(json.dumps(report, ensure_ascii=False))
    raise SystemExit(int(report["status"] != "pass"))
