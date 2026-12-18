"""Modern four-layer terrain with a witnessed pair and two independent layers.
Pass a modern game tag then middle, lead or tail. Use confirm_plan logs/MODWAR22-lead.plan --game MODWAR22
with the material pool. Numeric suffixes stay attached to their layer.
"""
from collections import Counter
from itertools import combinations
from pathlib import Path
import re,sys
root=next(p for p in Path(__file__).resolve().parents if (p/'scripts/snapshot.py').exists())
sys.path.insert(0,str(root/'scripts'))
import snapshot as s

def main(game,mode):
    paired_key={'lead':'begin','middle':'stem','tail':'end'}[mode]
    assert game in s.MODERN
    held=set(s.read(str(root/'snapshots'/(game.lower()+'.ids'))).by_pool()['material'])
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
    stem=game+'-'+mode
    for key,prefix in [('begin','twc/*'),('stem','_'),('end','_')]:
        pairs=key==paired_key
        parts=('_'.join(pair) for pair in sorted(edges)) if pairs else sorted(tokens)
        with (out/(stem+'.'+key)).open('w') as f:
            for part in parts:
                print('0,'+prefix+part,file=f)
    (out/(stem+'.plan')).write_text(f'label: {game} terrain with independent outer layers and {mode} pair\ngame: {game}\nbegin: @logs/{stem}.begin\nstem: @logs/{stem}.stem\nend: @logs/{stem}.end\nbare: no\n')

if __name__=='__main__': main(*sys.argv[1:])

