"""Compare opposite direct claims only after confirmed identity and scope matching."""
def conflicts(g):
    parent={n:n for n in g['nodes']}
    def root(n):
        while n!=parent[n]:
            parent[n]=parent[parent[n]];n=parent[n]
        return n
    for link in g['alignments']:parent[root(link['left'])]=root(link['right'])
    by_pair={};out=[]
    for e in g['edges'].values():
        if e['type']!='outperforms' or e['basis']!='direct' or not e['condition']:continue
        a,b=root(e['source']),root(e['target'])
        if a==b:continue
        scope=' '.join(e['condition'].split())
        for eid in by_pair.get((b,a,scope),[]):
            out.append(dict(edges=sorted([eid,e['id']]),condition=scope,reason='Opposite directed comparisons under matching declared scope; verify metric and study design'))
        by_pair.setdefault((a,b,scope),[]).append(e['id'])
    return out
