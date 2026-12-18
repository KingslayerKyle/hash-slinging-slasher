"""Project all ordered two-layer subsequences of MW7 blends, including
nonadjacent layers, then join two projections in the Rust plan engine.
Pass a local copy of PR 2992 material blob b39f177329db66186218fc725af58be46940f250.
Run bin/windows/confirm_plan.exe logs/projections.plan --game MODWAR7.
"""
from collections import Counter
from itertools import combinations
from pathlib import Path
import re,sys
root=next(p for p in Path(__file__).resolve().parents if (p/'scripts/snapshot.py').exists())
sys.path.insert(0,str(root/'scripts'))
import snapshot as s

def main(path):
    held=set(s.read(str(root/'snapshots/modwar7.ids')).by_pool()['material'])
    names=set(s.table_names('fnv1a_xmaterials_v2')) | set(s.confirmed_names('material'))
    with open(path, encoding='utf8') as f:
        names.update(line.strip().split(',')[-1] for line in f)
    pairs=set()
    edges=Counter()
    quads=set()
    for n in names:
        if not re.fullmatch(r'twc/\*\d+n?(?:_\d+n?){1,3}',n): continue
        if s.fnv1a(n,'MODWAR7','material') & s.ID_MASK not in held: continue
        t=tuple(n[5:].split('_'))
        if len(t)==2: pairs.add(t)
        if len(t)==4: quads.add(t)
        edges.update(set(combinations(t,2)))
    print(len(pairs),len(edges),len(quads),'held-out coverage',Counter((q[:2] in pairs and q[2:] in pairs,edges[q[:2]]>1 and edges[q[2:]]>1) for q in quads))
    out=root/'logs'
    out.mkdir(exist_ok=True)
    for side,prefix,suffix in [('begin','twc/*','_'),('stem','','')]:
        with (out/('projection.'+side)).open('w') as f:
            for pair in sorted(edges):
                print('0,'+prefix+'_'.join(pair)+suffix,file=f)
    (out/'projections.plan').write_text('label: MW7 ordered layer projections including skipped layers\ngame: MODWAR7\nbegin: @logs/projection.begin\nstem: @logs/projection.stem\nbare: no\n')

if __name__=='__main__': main(sys.argv[1])
