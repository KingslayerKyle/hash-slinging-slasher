"""MW4 only. Use confirm_plan logs/mw4/market.plan --game MODWAR7.
All seeds are checked against the MODWAR7 capture with the shared policies.
"""
from pathlib import Path
from collections import Counter,defaultdict
import re,sys
root=next(p for p in Path(__file__).resolve().parents if (p/'scripts/snapshot.py').exists())
sys.path.insert(0,str(root/'scripts'))
from generator_inputs import named_names
out=root/'logs/mw4'
out.mkdir(exist_ok=True,parents=True)
def held(kind):
    return named_names('MODWAR7',kind)
def plan(name,desc,b,m,e):
    lines=['game: MODWAR7','label: '+desc,'bare: no']
    for key,items in zip(('begin','stem','end'),(b,m,e)):
        path=out/(name+'.'+key)
        path.write_text(''.join('0,'+s+'\n' for s in sorted(items)),encoding='utf8')
        lines.append(key+': @logs/mw4/'+path.name)
    print(len(b),len(m),len(e),len(b)*len(m)*(len(e)+1))
    (out/(name+'.plan')).write_text('\n'.join(lines)+'\n')
# Refit render categories on the freshly verified MW4 prop corpus.
# Learn a render directory plus category only when it
# fronts several different cores. Reuse the object across product lines.
M=held('material')
I=held('image')
samples=[]
H=defaultdict(set)
end_counts=Counter()
for n in M|I:
    d,sep,p=n.rpartition('/')
    if p.startswith(('*','wpn_','veh_','ui_','icon_','hud_','vfx_','reticle_')):continue
    t=p.split('_')
    if len(t)<3:continue
    samples.append((d+sep,t))
    for i in (1,2,3):
        if i<len(t)-1:
            H[d+sep+'_'.join(t[:i])+'_'].add(t[i])
        if i<len(t):end_counts['_'+('_'.join(t[-i:]))]+=1
heads={k for k,v in H.items() if len(v)>=3 and k.count('_')>=2}
mids=set()
ends={k for k,v in end_counts.items() if v>=3}
for d,t in samples:
    for i in (1,2,3):
        if i>=len(t) or len(H[d+'_'.join(t[:i])+'_'])<2:continue
        for j in range(max(i+1,len(t)-3),len(t)+1):
            mids.add('_'.join(t[i:j]))
print(len(samples),len(H))
plan('market','MW4 prop product lines with transferable object cores and finishes',heads,mids,ends)

