"""Evidence-returning graph queries with explicit handling of ambiguous aliases."""
import argparse
import json
from kg import read
from identity import normal

def component(g,seeds):
    found=set(seeds)
    while True:
        prior=len(found)
        for link in g['alignments']:
            pair={link['left'],link['right']}
            if found & pair:found.update(pair)
        if len(found)==prior:return found

def candidates(g,term):
    if term in g['nodes']:return [g['nodes'][term]]
    return [n for n in g['nodes'].values() if term in n.get('identifiers',{}).values() or any(normal(term)==normal(v) for v in [n['label'],*n['aliases']])]

def query(g,entity,relation=None,direction='out',condition=None,basis='direct',target=None):
    matched=candidates(g,entity)
    if not matched:return dict(status='no_entity',nodes=[],edges=[],reason='Term absent from indexed graph under the stated vocabulary and sources')
    ids=component(g,[matched[0]['id']])
    if any(n['id'] not in ids for n in matched):
        return dict(status='ambiguous_entity',nodes=matched,edges=[],reason='Select a source-qualified node ID')
    field='source' if direction=='out' else 'target'
    edges=[e for e in g['edges'].values() if e[field] in ids and (relation is None or e['type']==relation) and (condition is None or e['condition']==condition) and (basis=='any' or e['basis']==basis)]
    other_ids=set()
    if target is not None:
        other=candidates(g,target)
        if not other:return dict(status="no_entity",term=target,nodes=[],edges=[],reason="Requested counterpart absent from graph")
        other_ids=component(g,[other[0]["id"]])
        if any(n["id"] not in other_ids for n in other):return dict(status="ambiguous_entity",term=target,nodes=other,edges=[],reason="Disambiguate the requested counterpart")
        opposite="target" if direction=="out" else "source"
        edges=[e for e in edges if e[opposite] in other_ids]
    nodes=ids|other_ids|{e[k] for e in edges for k in ('source','target')}
    return dict(status='found' if edges else 'no_supported_relation',nodes=[g['nodes'][n] for n in sorted(nodes)],edges=edges,
                documents={n:g['documents'][n]['file'] for n in {g['nodes'][k]['document'] for k in nodes}},
                scope=dict(entity=entity,relation=relation,direction=direction,condition=condition,basis=basis,target=target),
                interpretation='Only qualifying edges in the supplied corpus are returned.',
                conflicts=[c for c in g.get('conflicts',[]) if any(e['id'] in c['edges'] for e in edges)])

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('graph');a.add_argument('entity');a.add_argument('--relation');a.add_argument('--target');a.add_argument('--direction',choices=['in','out'],default='out');a.add_argument('--condition');a.add_argument('--basis',default='direct',choices=['direct','reported','inference','any']);o=a.parse_args()
    print(json.dumps(query(read(o.graph),o.entity,o.relation,o.direction,o.condition,o.basis,o.target),ensure_ascii=False,indent=1))
