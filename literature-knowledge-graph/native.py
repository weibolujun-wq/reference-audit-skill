"""Index organizer paragraph material or JATS without inventing PDF pages."""
import hashlib
import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET

META=("title","doi","authors","year","license","source_sha256","source_hash","sha256","source_url","url")
def digest(raw):return hashlib.sha256(raw).hexdigest()
def first(d,keys):
    return next((d[k] for k in keys if d.get(k) is not None and d[k]!=""),None)
def sid(d):return first(d,("source_id","document_id","paper_id"))
def plain(v):return " ".join(str(v).split())
def block(pid,text,section,origin):
    return dict(id=str(pid),paragraph_id=str(pid),text=text,section_hint=section or "",page=None,bbox=None,locator_type=origin)
def meta(d):
    fields={k:d[k] for k in META if d.get(k) not in (None,"")}
    for alias,key in [('DOI','doi'),('source_doi','doi'),('source_title','title'),('publication_year','year')]:
        if d.get(alias) and key not in fields:fields[key]=d[alias]
    return fields

def json_paragraphs(data,selected,allow_root):
    found=[];metadata={};issues=[]
    if allow_root and isinstance(data,dict) and sid(data) and str(sid(data))!=selected:raise ValueError("Source ID differs from the selected paper")
    def visit(obj,owner=None,section="",path="$"):
        if isinstance(obj,list):
            for i,v in enumerate(obj):visit(v,owner,section,f"{path}[{i}]")
            return
        if not isinstance(obj,dict):return
        owner=(None if path=="$" and not allow_root else sid(obj)) or owner
        newsection=first(obj,("section_title","section","heading"))
        if isinstance(newsection,str):section=newsection
        pid=first(obj,("paragraph_id","jats_id","pid","id"))
        txt=first(obj,("text","paragraph_text","content","paragraph","text_en","full_text"))
        if isinstance(txt,str) and pid is not None:
            if owner is None:
                if not allow_root:raise ValueError("Aggregate paragraph has no source_id at "+path)
                owner=selected
            if str(owner)==selected:
                found.append(dict(block(pid,txt,section,"organizer_paragraph"),source_path=path))
            return
        if str(owner)==selected or (allow_root and path=="$" and not owner):
            nested=obj.get("metadata")
            fields=meta(nested) if isinstance(nested,dict) else {}
            for k,v in {**fields,**meta(obj)}.items():metadata.setdefault(k,v)
        for key,value in obj.items():
            if key not in ("authors","references","citations","bibliography","metadata","license") and isinstance(value,(list,dict)):
                visit(value,owner,section,path+"."+key)
    visit(data)
    return found,metadata,issues
def xml_paragraphs(raw):
    root=ET.fromstring(raw)
    for el in root.iter():el.tag=el.tag.rsplit("}",1)[-1]
    articles=[root] if root.tag=='article' else root.findall('article')
    if len(articles)!=1:raise ValueError("Expected a single JATS article")
    root=articles[0];am=root.find("./front/article-meta")
    def text(el):return plain("".join(el.itertext())) if el is not None else ""
    metadata={};issues=[];out=[]
    if am is not None:
        metadata=dict(title=text(am.find("title-group/article-title")),doi=text(am.find("article-id[@pub-id-type='doi']")),
                      authors=[text(n.find("given-names"))+" "+text(n.find("surname")) for n in am.findall(".//contrib[@contrib-type='author']/name")],
                      license=text(am.find(".//permissions/license")))
    def walk(e,section,path):
        if e.tag in ("sec","abstract"):
            section=text(e.find("title")) or section
        if e.tag=="p":
            native=e.get("id") or e.get("{http://www.w3.org/XML/1998/namespace}id")
            if text(e):
                node=block(native or path,text(e),section,"jats_paragraph" if native else "xml_path")
                node["source_path"]=path
                if not native:node["paragraph_id"]=None
                out.append(node)
            return
        counts={}
        for ch in e:
            counts[ch.tag]=counts.get(ch.tag,0)+1
            walk(ch,section,path+f"/{ch.tag}[{counts[ch.tag]}]")
    for i,abstract in enumerate(root.findall('front/article-meta/abstract'),1):walk(abstract,"Abstract",f"/article/front/article-meta/abstract[{i}]")
    body=root.find("body")
    if body is not None:walk(body,"","/article/body")
    if any(b["paragraph_id"] is None for b in out):issues.append({"issue":"Some publisher paragraphs have only XML paths; retain organizer IDs when supplied."})
    return out,meta(metadata),issues

def material(path,source,metadata=None,aggregate=False):
    raw=path.read_bytes()
    if not source:raise ValueError("Native paragraph inputs require the source_id from the source record")
    source=str(source)
    if path.suffix.lower()==".xml":bs,local,issues=xml_paragraphs(raw)
    else:bs,local,issues=json_paragraphs(json.loads(raw),source,not aggregate)
    if not bs:raise ValueError("No identifiable paragraphs for "+source+" in "+path.name)
    if len({b["id"] for b in bs})!=len(bs):raise ValueError("Repeated paragraph ID in source "+source+"; resolve against the organizer's source record")
    entry=metadata or {}
    upstream=entry.get("metadata")
    info={**(meta(upstream) if isinstance(upstream,dict) else {}),**meta(entry)}
    if entry.get("material_sha256") and digest(raw).lower()!=str(entry["material_sha256"]).lower():
        raise ValueError("Material bytes differ from the declared material_sha256 for "+source)
    def doi(v):return re.sub(r'^https?://(?:dx\.)?doi\.org/','',str(v).strip(),flags=re.I).lower()
    if info.get("doi") and local.get("doi") and doi(info["doi"])!=doi(local["doi"]):raise ValueError("Conflicting DOI for "+source)
    local.update(info)
    for b in bs:b["source_id"]=source
    sha=digest(raw)
    return dict(document=path.name,sha256=digest((source+"\0"+sha).encode()),file_sha256=sha,source_id=source,
                metadata=local,locator_type="paragraph",blocks=bs,issues=issues)

def records(data):
    if isinstance(data,dict):
        data=first(data,("sources","papers","documents","articles","corpus"))
    if isinstance(data,dict) and any(k in data for k in ("sources","papers","documents","articles")):
        return records(data)
    if isinstance(data,dict):
        return [{"source_id":k,**v} for k,v in data.items() if isinstance(v,dict)]
    if not isinstance(data,list):raise ValueError("Manifest needs a list of sources or a mapping keyed by source_id")
    return data

def independent_material(folder,source,entry):
    """Recover a standalone text only when its own source ID or DOI identifies the paper."""
    want=str(meta(entry).get("doi","")).lower().removeprefix("https://doi.org/")
    matches=[]
    for candidate in sorted(folder.glob("*material*.json")):
        if candidate.name=="material.json":continue
        try:root=json.loads(candidate.read_bytes())
        except (ValueError,OSError):continue
        if not isinstance(root,dict):continue
        metadata=root.get("metadata") if isinstance(root.get("metadata"),dict) else {}
        owner=sid(root) or sid(metadata)
        doi=str(meta({**metadata,**root}).get("doi","")).lower().removeprefix("https://doi.org/")
        if owner and str(owner)!=source:continue
        if want and doi and want!=doi:continue
        if str(owner)==source or (want and want==doi):matches.append(candidate.resolve())
    return matches[0] if len(matches)==1 else None

def publisher_check(material_dir,index,entry):
    """Match a publisher XML to the paper by DOI; report the source of inline notation."""
    raw_name=first(entry,("publisher_xml","publisher_xml_file","jats_file"))
    if isinstance(raw_name,dict):raw_name=first(raw_name,("file","path","name"))
    paths=[material_dir/str(raw_name)] if raw_name else sorted(material_dir.glob("*publisher*.xml"))
    want=str(index["metadata"].get("doi","")).lower().removeprefix("https://doi.org/")
    for path in paths:
        try:
            if material_dir.resolve() not in path.resolve().parents:raise ValueError("Publisher XML outside source directory")
            payload=path.read_bytes();blocks,info,_=xml_paragraphs(payload)
            actual=str(info.get("doi","")).lower().removeprefix("https://doi.org/")
            if not actual or actual!=want:
                if raw_name:raise ValueError("Publisher DOI missing or disagrees with manifest")
                continue
            byid={b["paragraph_id"]:b for b in blocks if b["paragraph_id"]}
            compared=0;differences=[]
            for b in index["blocks"]:
                peer=byid.get(b["paragraph_id"])
                if peer:
                    compared+=1
                    if plain(b["text"])!=plain(peer["text"]):
                        differences.append(dict(paragraph_id=b["paragraph_id"],xml_path=peer["source_path"]))
            return dict(file=path.name,sha256=digest(payload),doi=actual,matched_paragraph_ids=compared,
                        differing_linearized_text=differences,
                        instruction="Inspect the original XML at the stated path for superscripts, subscripts and formulas.")
        except (OSError,ValueError,ET.ParseError) as exc:
            if raw_name:return dict(issue=str(exc))
    return None

def prepare(manifest,out):
    data=json.loads(manifest.read_bytes());out.mkdir(parents=True,exist_ok=False)
    job={"papers":[],"queries":[]};report=[];used={};dois={}
    for n,entry in enumerate(records(data),1):
        try:
            source=str(sid(entry) or entry.get("id") or "")
            if not source or source in used:raise ValueError("Missing or duplicate paper identity")
            aggregate=False
            name=first(entry,("material_file","material_path","json_file","file","path","filename","source_file"))
            if isinstance(name,dict):name=first(name,("path","file","name"))
            if not name:
                # A shared aggregate can only be partitioned by explicit paragraph owners.
                name="material.json";aggregate=True
            path=(manifest.parent/name).resolve()
            if manifest.parent.resolve() not in path.parents:raise ValueError("Material must be inside the corpus directory")
            if not path.is_file():raise ValueError("Declared material missing: "+str(name))
            if path.name=="material.json":aggregate=True
            try:ix=material(path,source,entry,aggregate)
            except ValueError as exc:
                if path.name!="material.json":raise
                alternate=independent_material(manifest.parent,source,entry)
                if not alternate or "material_sha256" in entry:raise
                path=alternate;ix=material(path,source,entry)
                ix["issues"].append(dict(issue="Used a separately identified paper file after aggregate indexing failed",detail=str(exc)))
            ix["document"]=path.relative_to(manifest.parent.resolve()).as_posix()
            if path.suffix.lower()!=".xml":
                comparison=publisher_check(manifest.parent,ix,entry)
                if comparison:
                    ix["metadata"]["publisher_comparison"]=comparison
                    if comparison.get("issue") or comparison.get("differing_linearized_text"):
                        ix["issues"].append(dict(issue="Review publisher XML against organizer text",detail=comparison))
            doi=str(ix["metadata"].get("doi","")).lower().removeprefix("https://doi.org/")
            if doi and doi in dois:raise ValueError("Another selected record has the same paper DOI: "+dois[doi])
            used[source]=True
            if doi:dois[doi]=source
            name=f"source-{n}.index.json";(out/name).write_text(json.dumps(ix,ensure_ascii=False,indent=1))
            job["papers"].append(dict(id=f"paper{n}",source_id=source,file=name,terms=[],relations=[]))
            report.append(dict(source_id=source,index=name,metadata=ix["metadata"],file=ix["document"],file_sha256=ix["file_sha256"],paragraphs=len(ix["blocks"]),issues=ix["issues"]))
        except (ValueError,KeyError,OSError,TypeError,ET.ParseError) as exc:report.append(dict(record=n,issue=str(exc)))
    (out/"job.json").write_text(json.dumps(job,ensure_ascii=False,indent=2))
    (out/"inventory.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    return report
if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("manifest",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args();r=prepare(a.manifest,a.out);print(json.dumps(r,ensure_ascii=False));raise SystemExit(int(any("issue" in x for x in r)))
