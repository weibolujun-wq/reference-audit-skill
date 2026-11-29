"""Create two synthetic input documents and their evidence-grounded example annotations."""
from pathlib import Path
import argparse
from kg import write,node_id
from index_paper import index
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('out',type=Path);d=ap.parse_args().out;d.mkdir(exist_ok=True,parents=True)
    for paper,name,sensor in [('one','Adaptive Filter','Sensor K'),('two','Array Frame','Sensor J')]:
        path=d/(paper+'.md');q=f'{name} (AF) uses {sensor}.';path.write_text('# Method\n\n'+q,encoding='utf8')
        ix=index(path);ev=[dict(anchor=ix['blocks'][-1]['id'],quote=q)]
        ents=[dict(key='method',type='method',label=name,aliases=['AF'],evidence=ev),dict(key='sensor',type='instrument',label=sensor,evidence=ev)]
        edges=[{'from':'method','to':'sensor','type':'uses','basis':'direct','evidence':ev}]
        write(d/(paper+'-index.json'),ix);write(d/(paper+'-input.json'),dict(sha256=ix['sha256'],entities=ents,relations=edges))
