"""MW4 only. Use confirm_plan logs/mw4/partsveh.plan --game MODWAR7.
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
# Cut at a recurrent component name rather than at a fixed token position.
# For each vehicle/weapon family, retain model-specific modifiers up to the
# first component and project component tails through measured rendering styles.
family=sys.argv[1]
assert family in ('veh','wpn')
material=held('material')
image=held('image')
visual={n for n in material|image if n.split('/')[-1].startswith(family+'_rex_')}
components=defaultdict(set)
for n in visual:
    t=n.split('/')[-1].split('_')
    for v in t[4:]:
        if v.isalpha() and len(v)>2: components[v].add('_'.join(t[2:4]))
pivot={v for v,models in components.items() if len(models)>=4}
prefixes=set()
dirs=set()
parts=set()
ends=set()
for n in visual:
    d,sep,base=n.rpartition('/')
    dirs.add(d+sep)
    t=base.split('_')
    if len(t)<5:continue
    at=next((i for i in range(4,len(t)) if t[i] in pivot),4)
    prefixes.add('_'.join(t[:at])+'_')
    for i in range(at+1,len(t)+1):
        parts.add('_'.join(t[at:i]))
        if i<len(t): ends.add('_'+'_'.join(t[i:]))
    if len(t)>5:ends.add('_'+t[-1])
for n in held('sound_alias')|held('xanim'):
    if family=='veh' and n.startswith('veh_rex_'):
        for i in range(4,min(7,len(n.split('_')))):
            prefixes.add('_'.join(n.split('_')[:i])+'_')
    if family=='wpn':
        m=re.match('rex_[vw]m_([a-z0-9]+_[a-z0-9]+)_',n)
        if m:prefixes.add('wpn_rex_'+m[1]+'_')
print(len(visual),len(pivot),len(dirs),len(prefixes))
plan('parts'+family,'MW4 '+family+' components split at repeated part names',{d+p for d in dirs for p in prefixes},parts,ends)

