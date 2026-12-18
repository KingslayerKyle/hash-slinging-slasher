"""Transfer non-adjacent token pairs between sibling visual asset families.
Usage: python contrib/frame_twins.py BLKOPSCW > candidates.txt
A pair is portable if it occurs with the same immediate frame in another
interior. Preserve an intervening word or phrase from the target.
"""
from collections import defaultdict
from pathlib import Path
import sys
root = next(p for p in Path(__file__).resolve().parents if (p/'scripts/snapshot.py').exists())
sys.path.insert(0,str(root/'scripts'))
import snapshot as s

def main(game):
    assert game in ('BLKOPSCW','BLKOPS04')
    held=s.read(str(root/'snapshots'/(game.lower()+'.ids'))).by_pool()
    for kind in ('image','material','xmodel','xanim'):
        table='fnv1a_'+('ximages' if kind=='image' else 'xmaterials' if kind=='material' else kind+'s')
        ids=set(held[kind])
        names=set(s.table_names(table)) | set(s.confirmed_names(kind))
        targets={n for n in names if (s.fnv1a(n,game,kind) & s.ID_MASK) in ids}
        print(kind,len(names),len(targets),file=sys.stderr,flush=True)
        tokens=[(n.split('_'),n in targets) for n in sorted(names) if n.isascii() and 5<=n.count('_')<=17]
        existing=names; del targets,names
        for gap in range(1,5):
            groups=defaultdict(set)
            def frames(t):
                for i in range(1,len(t)-gap-2):
                    j=i+gap+1
                    yield (t[i-1],t[j+1]),i,j
            for t,_ in tokens:
                for key,i,j in frames(t):
                    groups[key].add((t[i],t[j]))
            known=sent=0
            for t,active in tokens:
                if not active: continue
                for key,i,j in frames(t):
                    choices=groups[key]
                    if not 2<=len(choices)<=256: continue
                    for a,b in sorted(choices):
                        if a==t[i] or b==t[j]: continue
                        u=t.copy()
                        u[i],u[j]=a,b
                        n='_'.join(u)
                        if n in existing: known+=1
                        else:
                            sent+=1
                            print(n)
            print(kind,gap,known,sent,file=sys.stderr,flush=True)
            del groups
        del tokens,existing
if __name__=='__main__': main(sys.argv[1])

