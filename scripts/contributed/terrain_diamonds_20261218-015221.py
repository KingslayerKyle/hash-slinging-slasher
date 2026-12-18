"""MW7 terrain diamonds. Supply the material file from upstream PR 2992
(Git blob b39f177329db66186218fc725af58be46940f250) as first argument.
Use --measure for counts only. Otherwise pipe into confirm_list --game MODWAR7.
"""
from collections import defaultdict, Counter
from itertools import combinations, permutations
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
    graph=defaultdict(set)
    known=set()
    for name in names:
        if not re.fullmatch(r'twc/\*\d+n?(?:_\d+n?){1,3}',name): continue
        if s.fnv1a(name,'MODWAR7','material') & s.ID_MASK not in held: continue
        t=tuple(name[5:].split('_'))
        if len(t)==4:
            known.add(t)
        else:
            for a,b in combinations(set(t),2):
                graph[a].add(b)
                graph[b].add(a)
    print('held quads',len(known),'edge histogram',Counter(sum(b in graph[a] for a,b in combinations(t,2)) for t in known),file=sys.stderr)
    # Each diamond has a unique shared edge. A complete clique has six,
    # so only expand its lexicographically first edge.
    count=0
    for a in sorted(graph):
        for b in sorted(graph[a]):
            if a>=b: continue
            for c,d in combinations(sorted(graph[a]&graph[b]),2):
                if d in graph[c] and b>c: continue
                count+=1
                if '--measure' not in sys.argv:
                    for t in permutations((a,b,c,d)):
                        if t not in known: print('twc/*'+'_'.join(t))
    print(count,'diamonds, max candidates',count*24,file=sys.stderr)
if __name__=='__main__': main(sys.argv[1])
