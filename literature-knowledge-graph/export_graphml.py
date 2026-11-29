"""Interoperable directed GraphML retaining source records and identity links."""
import argparse,json
from xml.etree import ElementTree as X
from kg import read
def export(g,path):
    root=X.Element('graphml',xmlns='http://graphml.graphdrawing.org/xmlns')
    for k in ('label','record'):
        X.SubElement(root,'key',id=k,**{'for':'all','attr.name':k,'attr.type':'string'})
    graph=X.SubElement(root,'graph',edgedefault='directed')
    def data(el,n,rec):
        X.SubElement(el,'data',key='label').text=n
        X.SubElement(el,'data',key='record').text=json.dumps(rec,ensure_ascii=False)
    data(graph,'sources',{'documents':g['documents'],'conflicts':g['conflicts'],'review':g['review']})
    for n in g['nodes'].values():data(X.SubElement(graph,'node',id=n['id']),n['label'],n)
    for e in g['edges'].values():data(X.SubElement(graph,'edge',id=e['id'],source=e['source'],target=e['target']),e['type'],e)
    for i,e in enumerate(g['alignments']):data(X.SubElement(graph,'edge',id=f'align-{i}',source=e['left'],target=e['right'],directed='false'),'same_entity',e)
    X.ElementTree(root).write(path,encoding='utf-8',xml_declaration=True)
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('graph');ap.add_argument('out');a=ap.parse_args();export(read(a.graph),a.out)
