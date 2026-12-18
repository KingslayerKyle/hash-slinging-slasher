"""MW4 only. Use confirm_plan logs/mw4/firsttake.plan --game MODWAR7.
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
# The first numbered take is a low-cost test of a whole alias family.
# Keep the beginning of a shot, vary its action, then borrow a performer
# or performer + movement cue. Only use endings seen in MW4.
heads=set()
actions=set()
roles=set()
roles2=set()
counts=Counter()
allnames=held('xanim')|held('sound_alias')
for n in allnames:
    m=re.match(r'^(rex_(?:[a-z]+_\d{3,4}|esc|nyc|mumbai|cap|dmz)_)(.+)$',n)
    if not m: continue
    h=m[1]
    t=m[2].split('_')
    if t[-1].isdigit():t.pop()
    if not t:continue
    roles.add(t[-1])
    if len(t)>=2: roles2.add('_'.join(t[-2:]))
    for i in range(len(t)):
        if i<len(t)-1 or i==0:
            heads.add(h+('_'.join(t[:i])+'_' if i else ''))
        for j in range(i+1,min(i+4,len(t))+1):
            actions.add('_'.join(t[i:j]))
    if n.endswith('_01'):counts[t[-1]]+=1
ends={'_01'}|{'_'+r+'_01' for r in roles|roles2}
ends.update('_'+r+'_'+k+'_01' for k,c in counts.items() if c>=48 for r in roles)
print(len(roles),len(roles2),counts.most_common(12))
plan('firsttake','MW4 campaign first take with split scene, action and performer cue',heads,actions,ends)


