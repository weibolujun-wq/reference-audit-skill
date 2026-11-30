"""Build and query a source-linked literature graph (Python 3.9+, standard library)."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from index_paper import clean

TYPES={'method','dataset','task','metric','material','person','result','concept','instrument','paper'}
RELS={'uses','evaluated_on','measured_by','compared_with','outperforms','supports','contradicts','reported_by','associated_with','has_result','stores','provides','includes','source_relation'}
def key(*items):
    return sha256(json.dumps(items,ensure_ascii=False,sort_keys=True).encode()).hexdigest()[:24]
def read(path):return json.loads(Path(path).read_bytes())
def write(path,obj):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with NamedTemporaryFile('w',encoding='utf8',dir=path.parent,delete=False) as f:
        json.dump(obj,f,ensure_ascii=False,indent=1);f.write('\n')
    os.replace(f.name,path)
def evidence(ref,blocks):
    b=blocks.get(ref.get('anchor'))
    if not b:raise ValueError('unknown_anchor')
    text=b["text"] if b.get("source_id") else clean(b["text"])
    q=ref.get("quote","") if b.get("source_id") else clean(ref.get("quote",""))
    if not q or q not in text:raise ValueError('quote_missing')
    pos=ref.get('start',text.index(q))
    if 'start' not in ref and text.find(q,text.index(q)+1)>=0:raise ValueError('ambiguous_quote')
    if not isinstance(pos,int) or pos<0 or text[pos:pos+len(q)]!=q:raise ValueError('bad_offset')
    provenance={k:b[k] for k in ('source_id','paragraph_id','locator_type','source_path') if k in b}
    return dict(**provenance,anchor=b['id'],page=b['page'],section=b['section_hint'],bbox=b.get('bbox'),quote=q,start=pos,end=pos+len(q))
def node_id(doc,kind,local):return 'n-'+key(doc,kind,local)
def build(index,annotation,previous=None):
    doc=index.get('sha256')
    if not doc or doc!=annotation.get('sha256'):raise ValueError('document version mismatch')
    g=json.loads(json.dumps(previous)) if previous else dict(documents={},nodes={},edges={},alignments=[],review=[])
    if doc in g['documents']:
        if g['documents'][doc]['annotation']==key(annotation):return g
        raise ValueError('changed annotation for same version: rebuild this corpus from source annotations')
    g['documents'][doc]=dict(file=index['document'],annotation=key(annotation),issues=index.get('issues',[]))
    g['documents'][doc].update({k:index[k] for k in ("source_id","file_sha256","metadata","locator_type") if k in index})
    blocks={b['id']:b for b in index['blocks']};local={}
    def reject(kind,row,reason):g['review'].append(dict(document=doc,kind=kind,input=row,reason=str(reason)))
    for n in annotation['entities']:
        try:
            ident=n['key'];kind=n['type'];name=n['label']
            if not ident or not name or kind not in TYPES or ident in local:raise ValueError('invalid or duplicate local entity')
            refs=[evidence(e,blocks) for e in n['evidence']]
            for term in [name,*n.get('aliases',[])]:
                from edgecheck import occurrences
                if not term or not any(occurrences(term,r['quote']) for r in refs):raise ValueError('ungrounded label or alias')
            from identity import intrinsic
            ids=intrinsic(n,refs)
            uid=node_id(doc,kind,ident);local[ident]=uid
            g['nodes'][uid]=dict(id=uid,document=doc,label=name,type=kind,aliases=n.get('aliases',[]),identifiers=ids,evidence=refs)
        except (KeyError,ValueError,TypeError) as exc:reject('entity',n,exc)
    from identity import align
    align(g,local,annotation.get('align',[]),reject)
    for e in annotation['relations']:
        try:
            s,t=local[e['from']],local[e['to']];rel=e['type']
            if s==t or rel not in RELS:raise ValueError('invalid relation')
            refs=[evidence(r,blocks) for r in e['evidence']]
            if not refs:raise ValueError('missing evidence')
            basis=e.get('basis','direct');condition=e.get('condition','')
            if basis not in ('direct','reported','inference'):raise ValueError('unresolved evidence')
            from edgecheck import guard
            guard(g['nodes'][s],g['nodes'][t],e,refs)
            uid='e-'+(key(doc,s,rel,t,condition,basis,refs,e["predicate_phrase"]) if rel=="source_relation" else key(doc,s,rel,t,condition,basis,refs))
            g['edges'][uid]=dict(id=uid,document=doc,source=s,target=t,type=rel,condition=condition,basis=basis,evidence=refs,rationale=e.get('rationale',''),derivation=e.get('derivation',''),comparison=e.get('comparison'),predicate_phrase=e.get('predicate_phrase'))
        except (ValueError,KeyError,TypeError) as exc:reject('relation',e,exc)
    for collection in (g["nodes"],g["edges"]):
        for record in collection.values():
            if record["document"]==doc and index.get("source_id"):
                record["source_id"]=index["source_id"]
                record["paragraph_ids"]=list(dict.fromkeys(r["paragraph_id"] for r in record["evidence"] if r.get("paragraph_id")))
    from conflicts import conflicts
    g["conflicts"]=conflicts(g)
    return g

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('index');ap.add_argument('annotation');ap.add_argument('output');ap.add_argument('--previous')
    a=ap.parse_args()
    if Path(a.output).resolve() in {Path(a.index).resolve(),Path(a.annotation).resolve()}:ap.error('output overlaps source')
    try:g=build(read(a.index),read(a.annotation),read(a.previous) if a.previous else None)
    except (ValueError,OSError,KeyError,TypeError) as exc:ap.exit(2,f'Build failed: {exc}\n')
    g['status']='partial' if g['review'] or any(d['issues'] for d in g['documents'].values()) or not g['edges'] or g['conflicts'] else 'built'
    write(a.output,g)
    print(json.dumps({k:len(g[k]) for k in ('nodes','edges','alignments','conflicts','review')}))
