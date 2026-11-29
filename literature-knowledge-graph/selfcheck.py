"""Replay evidence and direction tests and optionally fetch two pinned scientific PDFs."""
import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path
from xml.etree import ElementTree as ET
from corpus import run
from edgecheck import guard
from kg import read,write
from query import query
from identity import intrinsic,align

HERE=Path(__file__).resolve().parent
def check(ok,description):
    if not ok:raise AssertionError(description)
    print('PASS',description)
def accepts(edge,quotes,rev=False):
    a={"label":"Adaptive Filter"};b={"label":"Sensor K"}
    try:guard(*( (b,a) if rev else (a,b) ),edge,[{"quote":s} for s in quotes])
    except ValueError:return False
    return True
def offline(out):
    fixture=read(HERE/'example-corpus.json');out.mkdir(parents=True,exist_ok=False)
    for f,t in fixture['materials'].items():(out/f).write_text(t)
    manifest=out/'job.json';write(manifest,fixture['manifest'])
    r=run(manifest,out/'sample');g=read(out/'sample/graph.json')
    check(r['query_statuses']==['found','ambiguous_entity','found_path','found'],'positive, homonym, two-paper and evaluation queries')
    check(len(g['edges'])==4 and len(g['alignments'])==2 and r['source_nodes']==9 and r['canonical_entities']==7,'canonical groups preserve all source nodes')
    check(query(g,'Reader Unit','uses',target='Sensor K')['status']=='no_supported_relation','a different object cannot answer a requested direct-edge query')
    check(query(g,'Reader Unit','uses',target='Adaptive Filter')['status']=='found','target-specific relation resolves a confirmed peer')
    check(query(g,'reader unit','uses')['status']=='found','long-name case variant lookup')
    check(len(ET.parse(out/'sample/graph.graphml').findall('.//{*}edge'))==6,'GraphML reopens with source and equivalence edges')
    for e in g['edges'].values():
        doc=g['documents'][e['document']]['file']
        ix=read(out/'sample/indexes'/('one.json' if doc=='one.md' else 'two.json'))
        blocks={b['id']:' '.join(b['text'].split()) for b in ix['blocks']}
        assert all(blocks[x['anchor']][x['start']:x['end']]==x['quote'] for x in e['evidence'])
    check(True,'every example edge quote resolves at its saved offset')
    run(manifest,out/'repeat')
    check(read(out/'sample/graph.json')==read(out/'repeat/graph.json') and read(out/'sample/queries.json')==read(out/'repeat/queries.json'),'deterministic rerun')
    job=fixture['manifest'];write(out/'first.json',dict(papers=job['papers'][:1],queries=[]));run(out/'first.json',out/'first')
    check({v['id'] for v in read(out/'first/entities.json')}<={v['id'] for v in read(out/'sample/entities.json')},'existing canonical IDs retained when the second paper joins')
    job['papers'].append(dict(id='absent',file='missing.txt'));write(out/'missing.json',job)
    partial=run(out/'missing.json',out/'missing')
    check(partial['status']=='partial' and partial['relations']==4 and partial['review'][-1]['paper']=='absent','missing paper preserves grounded subgraph')
    cases=[
      ('Adaptive Filter uses Sensor K.','uses',False,True),('Adaptive Filter uses Sensor K.','uses',True,False),
      ('Adaptive Filter does not use Sensor K.','uses',False,False),('Previous work reported that Adaptive Filter uses Sensor K.','uses',False,False),
      ('Adaptive Filter and Sensor K were mentioned together.','evaluated_on',False,False),
      ('Sensor K was used by Adaptive Filter.','uses',False,True),('Sensor K was used by Adaptive Filter.','uses',True,False)]
    check(all(accepts(dict(type=rel),[s],rev)==want for s,rel,rev,want in cases),'same seven direction and attribution controls as previous version')
    check(accepts(dict(type='uses',basis='reported'),[cases[3][0]]),'attributed finding can be retained in reported layer')
    check(not accepts(dict(type='uses',condition='90%'),[cases[0][0]]),'fabricated numerical condition withheld')
    check(not accepts(dict(type='uses'),['Adaptive Filter uses Sensor Kit.']),'short name cannot match a longer identifier')
    compare=dict(type='outperforms',condition='test split',comparison=dict(metric='Error',unit='%',better='lower',left='1.20',right='2.50'))
    rows=['test split | Error (%) | lower is better','Adaptive Filter | 1.20','Sensor K | 2.50']
    check(accepts(compare,rows),'comparison binds direction, header, unit, scope and both values')
    check(not accepts(dict(compare,comparison=dict(compare['comparison'],better='higher')),rows),'metric direction conflict withheld')
    check(not accepts(compare,[rows[0],rows[1],'Sensor K | 1.20']),'table value assigned to wrong object withheld')
    fake=dict(type='method',label='Adaptive Filter',identifiers={'doi':'10.5555/example'})
    try:intrinsic(fake,[{'quote':'Adaptive Filter 10.5555/example'}])
    except ValueError:check(True,'method cannot inherit DOI of containing paper')
    else:raise AssertionError('Cross-granularity identifier')
def real(out):
    src=read(HERE/'published-manifest.json')
    papers=[('https://arxiv.org/pdf/1706.03762v7','bdfaa68d8984f0dc02beaca527b76f207d99b666d31d1da728ee0728182df697'),
            ('https://aclanthology.org/N19-1423.pdf','987545ffb087f1ece898142c403a516baeabeb70ce19089397fac6f7db12c3d4')]
    for paper,(url,sha) in zip(src['papers'],papers):
        with urllib.request.urlopen(url,timeout=30) as f:data=f.read()
        if hashlib.sha256(data).hexdigest()!=sha:raise ValueError("PDF version changed at "+url)
        (out/paper['file']).write_bytes(data)
    p=out/'published.json';write(p,src);report=run(p,out/'published')
    check(report['query_statuses']==['found','found','found_path','no_supported_relation'],'four queries on real PDFs')
    g=read(out/'published/graph.json')
    actual={(g['nodes'][e['source']]['label'],g['nodes'][e['target']]['label'],e['evidence'][0]['page']) for e in g['edges'].values()}
    expected={('BERT','Transformer',13),('BERT','masked language models',2),('Transformer','multi-head attention',5),('Transformer','attention mechanisms',1)}
    check(actual==expected,'real edge endpoints and source PDF pages')
    answer=read(out/'published/queries.json')[2]['result']['paths'][0]
    check(len(answer)==2 and answer[0]['document']!=answer[1]['document'],'published cross-paper path returns both independent citations')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('out',type=Path);p.add_argument('--published',action='store_true')
    a=p.parse_args();offline(a.out)
    if a.published:real(a.out)
