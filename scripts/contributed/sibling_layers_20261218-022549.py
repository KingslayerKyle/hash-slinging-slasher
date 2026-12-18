"""Terrain layer projection using sibling material directories.
Usage: python contrib/sibling_layers.py MODWAR22 twc
Run confirm_plan logs/siblings-MODWAR22-twc.plan --game MODWAR22 with material selected.
All ordered pairs, including pairs that skip layers, come from the same game's capture.
"""
from collections import Counter
from itertools import combinations
from pathlib import Path
import re,sys
root=next(p for p in Path(__file__).resolve().parents if (p/'scripts/snapshot.py').exists())
sys.path.insert(0,str(root/'scripts'))
import snapshot as s

def main(game,directory):
    assert game in s.MODERN and re.fullmatch('[a-z]+',directory)
    held=set(s.read(str(root/'snapshots'/(game.lower()+'.ids'))).by_pool()['material'])
    names=set(s.table_names('fnv1a_xmaterials_v2')) | set(s.confirmed_names('material'))
    counts,local,edges=Counter(),Counter(),Counter()
    quads=set()
    for n in names:
        m=re.fullmatch(r'([a-z]+)/\*(\d+(?:d?n)?(?:_\d+(?:d?n)?){1,3})',n)
        if not m or s.fnv1a(n,game,'material') & s.ID_MASK not in held: continue
        t=tuple(m[2].split('_'))
        counts[m[1]]+=1
        pairs=set(combinations(t,2))
        edges.update(pairs)
        if m[1]==directory:
            local.update(pairs)
            if len(t)==4: quads.add(t)
    print(counts.most_common(12),len(local),len(edges))
    print('held out, local vs combined',Counter(tuple(min(e[q[:2]],e[q[2:]])>1 for e in (local,edges)) for q in quads))
    assert local
    out=root/'logs'
    out.mkdir(exist_ok=True)
    stem=f'siblings-{game}-{directory}'
    for key,prefix,suffix in [('begin',directory+'/*','_'),('stem','','')]:
        with (out/(stem+'.'+key)).open('w') as f:
            for a,b in sorted(edges):
                print('0,'+prefix+a+'_'+b+suffix,file=f)
    (out/(stem+'.plan')).write_text(f'label: {game} {directory} pairs from sibling terrain directories\ngame: {game}\nbegin: @logs/{stem}.begin\nstem: @logs/{stem}.stem\nbare: no\n')

if __name__=='__main__': main(*sys.argv[1:])
