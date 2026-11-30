"""Replay ground-truth checks for multi-column observations and entity alignment."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
from corpus import run,ask,canonical
from edgecheck import guard
from kg import read,write

def check(value,name):
    if not value:raise AssertionError(name)
    print("PASS",name)
def fixture(out):
    (out/"trial.md").write_text("# Pilot\n\nAlpha Reader uses Prism Sensor and Beta Reader uses Halo Sensor.\n\nAlpha Reader uses Prism Sensor and Halo Sensor.\n\n| Method | A | B |\n|---|---|---|\n| Alpha Reader | 5.10 | 4.20 |\n| Beta Reader | 5.80 | — |\n")
    terms=[dict(key=k,label=name,type=t) for k,name,t in [('a','Alpha Reader','method'),('b','Beta Reader','method'),('p','Prism Sensor','instrument'),('h','Halo Sensor','instrument')]]
    table=dict(page=1,row_header='Method',columns=['A','B'],rows={'a':'Alpha Reader','b':'Beta Reader'})
    first=dict(id='trial',file='trial.md',terms=terms,tables=[table])
    papers=[first]
    for pid,doi in [('one','10.5555/alpha'),('bridge',''),('three','10.5555/beta')]:
        (out/(pid+'.txt')).write_text('Study record Common Survey '+doi+'.')
        term=dict(key='p',label='Common Survey',type='paper',identifiers={'doi':doi} if doi else {})
        p=dict(id=pid,file=pid+'.txt',terms=[term])
        if pid!='one':p['align']=[{'local':'p','with':['one' if pid=='bridge' else 'bridge','p'],'shared':'Common Survey','reason':'Proposed match by full title.'}]
        papers.append(p)
    queries=[{'measurement':{'entity':'Beta Reader','relative_to':'Alpha Reader','column':'A'}},{'measurement':{'entity':'Beta Reader','column':'B'}},{'entity':'Common Survey'}]
    return dict(papers=papers,queries=queries)
def offline(out):
    out.mkdir(parents=True,exist_ok=False);job=fixture(out);manifest=out/'manifest.json';write(manifest,job);run(manifest,out/'result')
    g=read(out/'result/graph.json');answers=read(out/'result/queries.json')
    pairs={(g['nodes'][e['source']]['label'],g['nodes'][e['target']]['label']) for e in g['edges'].values() if e['type']=='uses'}
    check(pairs=={('Alpha Reader','Prism Sensor'),('Beta Reader','Halo Sensor'),('Alpha Reader','Halo Sensor')},'independent clauses and coordinated objects retain the right endpoints')
    check(len(g['alignments'])==1 and answers[2]['result']['status']=='ambiguous_entity','conflicting DOI cannot be merged through an untagged publication')
    check(answers[0]['result']['difference']=='0.70','exact decimal subtraction in same column')
    check(answers[1]['result']['status']=='no_observation' and answers[1]['result']['unresolved'][0]['raw']=='—' and any(x.get('raw')=='—' for x in g['review']),'missing cell reported independently, remaining observations retained')
    blocks={b['id']:' '.join(b['text'].split()) for b in read(out/'result/indexes/trial.json')['blocks']}
    for o in g['measurements'].values():
        for r in (o['cell'],o['row'],o['header']):assert blocks[r['anchor']][r['start']:r['end']]==r['quote']
    check(True,'cell, row and header reproduce from exact source offsets')
    check('0.70' in (out/'result/answers.md').read_text(),'human-readable answer includes the derived result')
    _,membership=canonical(g)
    check(ask(g,dict(entity='Alpha Reader',target='Prism Sensor',path=['uses'],condition='missing scope'),membership)['status']=='no_supported_path','path query respects its condition')
    check(ask(g,dict(entity='Prism Sensor',target='Alpha Reader',path=['uses'],direction='in'),membership)['status']=='found_path','incoming path retains its original directed edge')
    left={'label':'Alpha Reader'};right={'label':'Beta Reader'}
    def supported(condition,text):
        try:guard(left,right,{'type':'outperforms','condition':condition},[{'quote':text}])
        except ValueError:return False
        return True
    text="Alpha Reader outperforms Beta Reader at 10 K, but not at 20 K."
    check(supported('10 K',text) and not supported('20 K',text) and not supported('10 C',text),'comparison conditions belong to the affirmative clause with matching unit')
    bad=deepcopy(job);bad['papers'][0]['tables'][0]['columns']=['Missing'];write(out/'bad.json',bad);run(out/'bad.json',out/'bad')
    check(not read(out/'bad/graph.json').get('measurements') and read(out/'bad/run.json')['review'],'absent header cannot fall through to another column')
def published(out,pdf):
    data=pdf.read_bytes()
    expected='987545ffb087f1ece898142c403a516baeabeb70ce19089397fac6f7db12c3d4'
    check(hashlib.sha256(data).hexdigest()==expected,'published BERT PDF version')
    (out/'bert.pdf').write_bytes(data)
    job=read(Path(__file__).with_name('table-example.json'));write(out/'paper.json',job);run(out/'paper.json',out/'paper')
    r=[q['result'] for q in read(out/'paper/queries.json')];obs=read(out/'paper/graph.json')['measurements']
    check(len(obs)==6 and {v['page'] for v in obs.values()}=={6},'six real table cells on physical page six')
    check(r[0]['observations'][0]['raw']=='66.4' and r[2]['observations'][0]['raw']=='75.1','RTE and Average map to distinct printed columns')
    check(r[1]['difference']=='3.7' and all(v['column']=='RTE' for v in r[1]['observations']),'published same-column difference with both source rows')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('out',type=Path);p.add_argument('--bert-pdf',type=Path)
    a=p.parse_args();offline(a.out)
    if a.bert_pdf:published(a.out,a.bert_pdf)
