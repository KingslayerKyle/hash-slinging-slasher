"""Four-layer MW7 terrain with a witnessed inner or leading pair and free outer layers.
Pass middle or lead. Use confirm_plan logs/free-middle.plan --game MODWAR7
with the material pool. Numeric suffixes stay attached to their layer.
"""
from collections import Counter
from itertools import combinations
from pathlib import Path
import re,sys
root=next(p for p in Path(__file__).resolve().parents if (p/'scripts/snapshot.py').exists())
sys.path.insert(0,str(root/'scripts'))
import snapshot as s

def main(mode):
    assert mode in ('middle','lead')
    game='MODWAR7'
    held=set(s.read(str(root/'snapshots/modwar7.ids')).by_pool()['material'])
    names=set(s.table_names('fnv1a_xmaterials_v2')) | set(s.confirmed_names('material'))
    edges=Counter()
    tokens=set()
    quads=set()
    for n in names:
        m=re.fullmatch(r'[a-z]+/\*(\d+(?:d?n)?(?:_\d+(?:d?n)?){1,3})',n)
        if not m or s.fnv1a(n,game,'material') & s.ID_MASK not in held: continue
        t=tuple(m[1].split('_'))
        tokens.update(t)
        edges.update(set(combinations(t,2)))
        if n.startswith('twc/') and len(t)==4: quads.add(t)
    print('held out, three adjacent positions',Counter(tuple(edges[q[i:i+2]]>1 for i in range(3)) for q in quads))
    out=root/'logs'
    out.mkdir(exist_ok=True)
    stem='free-'+mode
    for key,prefix in [('begin','twc/*'),('stem','_'),('end','_')]:
        pairs=key==('begin' if mode=='lead' else 'stem')
        parts=('_'.join(pair) for pair in sorted(edges)) if pairs else sorted(tokens)
        with (out/(stem+'.'+key)).open('w') as f:
            for part in parts:
                print('0,'+prefix+part,file=f)
    (out/(stem+'.plan')).write_text(f'label: MW7 terrain with independent outer layers and {mode} pair\ngame: MODWAR7\nbegin: @logs/{stem}.begin\nstem: @logs/{stem}.stem\nend: @logs/{stem}.end\nbare: no\n')

if __name__=='__main__': main(sys.argv[1])
