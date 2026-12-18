"""MW4 only. Use confirm_plan logs/mw4/district.plan --game MODWAR7.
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
    lines=['game: MODWAR7','label: '+desc,'bare: yes']
    for key,items in zip(('begin','stem','end'),(b,m,e)):
        path=out/(name+'.'+key)
        path.write_text(''.join('0,'+s+'\n' for s in sorted(items)),encoding='utf8')
        lines.append(key+': @logs/mw4/'+path.name)
    print(len(b),len(m),len(e),(len(b)+1)*len(m)*(len(e)+1))
    (out/(name+'.plan')).write_text('\n'.join(lines)+'\n')
# Learn region-optional categories by seeing the same category after
# several regions and with no region at all. Transfer object cores through
# whole render-directory + region pairs; keep texture endings intact.
M=held('material')
I=held('image')
regions={'ee','as','un','uk','me','eu','jup','t10','rex','iw9','mtl','sat','sgon'}
styles=Counter()
bare=Counter()
samples=[]
parents=defaultdict(set)
for n in M|I:
    d,sep,part=n.rpartition('/')
    if part.startswith(('*','veh_','wpn_','vfx_','ui_','hud_','icon_')): continue
    t=part.split('_')
    if len(t)<3:continue
    pref=''
    if t[0] in regions:
        pref=t.pop(0)+'_'
        parents[t[0]].add(pref)
    else:bare[t[0]]+=1
    samples.append((d+sep,pref,t))
cats={k for k,v in parents.items() if len(v)>=2 and bare[k]>=2}
cores=set()
finishes=Counter()
for d,p,t in samples:
    if t[0] not in cats:continue
    styles[d+p]+=1
    if not d:styles['li_'+p]+=1
    for i in range(max(2,len(t)-3),len(t)+1):
        cores.add('_'.join(t[:i]))
        if i<len(t):finishes['_'+('_'.join(t[i:]))]+=1
    for i in range(1,min(4,len(t))):
        finishes['_'+('_'.join(t[-i:]))]+=1
# The engine accepts the empty directory as a bare stem.
b=set(styles)-{''}
ends={v for v,c in finishes.items() if c>=3}
print(len(cats),len(samples),len(styles))
plan('district','MW4 region-optional prop categories with render directory and finish',b,cores,ends)

