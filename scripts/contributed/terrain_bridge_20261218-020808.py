"""Build a plan pairing two terrain layers sharing a third layer with
a co-observed pair. Use upstream PR 2992 material file as first argument
(blob b39f177329db66186218fc725af58be46940f250). Supply left or right
as second argument to choose which half contains the unobserved pair.
Run confirm_plan logs/bridge-left.plan --game MODWAR7 with material selected.
"""
from collections import Counter,defaultdict
from itertools import combinations
from pathlib import Path
import re,sys
root=next(p for p in Path(__file__).resolve().parents if (p/'scripts/snapshot.py').exists())
sys.path.insert(0,str(root/'scripts'))
import snapshot as s

def main(path,side):
    assert side in ('left','right','both')
    held=set(s.read(str(root/'snapshots/modwar7.ids')).by_pool()['material'])
    names=set(s.table_names('fnv1a_xmaterials_v2')) | set(s.confirmed_names('material'))
    with open(path, encoding='utf8') as f:
        names.update(line.strip().split(',')[-1] for line in f)
    graph=defaultdict(set)
    edges=Counter()
    quads=set()
    for n in names:
        if not re.fullmatch(r'twc/\*\d+n?(?:_\d+n?){1,3}',n): continue
        if s.fnv1a(n,'MODWAR7','material') & s.ID_MASK not in held: continue
        t=tuple(n[5:].split('_'))
        if len(t)==4: quads.add(t)
        edges.update(set(combinations(t,2)))
        for a,b in combinations(set(t),2):
            graph[a].add(b)
            graph[b].add(a)
    def category(pair,q):
        if edges[pair]>1: return 'seen'
        a,b=pair
        if (graph[a]&graph[b])-set(q): return 'bridge'
        return 'other'
    print('held out',Counter((category(q[:2],q),category(q[2:],q)) for q in quads))
    def bridges():
        for a in sorted(graph):
            reach=set()
            for b in graph[a]: reach.update(graph[b])
            for c in sorted(reach):
                if c!=a and (a,c) not in edges: yield a,c
    out=root/'logs'
    out.mkdir(exist_ok=True)
    stem='bridge-'+side
    for key,half,prefix,suffix in [('begin','left','twc/*','_'),('stem','right','','')]:
        pairs=bridges() if side in (half,'both') else sorted(edges)
        with (out/(stem+'.'+key)).open('w') as f:
            for i,pair in enumerate(pairs,1):
                print('0,'+prefix+'_'.join(pair)+suffix,file=f)
            print(half,i)
    (out/(stem+'.plan')).write_text(f'label: MW7 shared neighbor terrain pairs {side}\ngame: MODWAR7\nbegin: @logs/{stem}.begin\nstem: @logs/{stem}.stem\nbare: no\n')

if __name__=='__main__': main(*sys.argv[1:])
