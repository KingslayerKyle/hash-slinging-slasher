"""MW4 only. Use confirm_plan logs/mw4/scene.plan --game MODWAR7.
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
# Preserve the mission and sequence number together. Transfer a scene
# description between animations and dialogue, including shot edits and roles.
heads=set()
stems=set()
roles=Counter()
numbers=set()
endings=set()
for n in held('sound_alias')|held('xanim'):
    m=re.fullmatch(r'(rex_[a-z]+_\d{3,4}_)(.+)',n)
    if not m: continue
    heads.add(m[1])
    t=m[2].split('_')
    if t[-1].isdigit():
        numbers.add('_'+t.pop())
    if len(t)<2:continue
    roles[t[-1]]+=1
    for i in range(1,min(len(t),4)):
        endings.add('_'+'_'.join(t[-i:]))
    for i in range(1,len(t)+1):
        stems.add('_'.join(t[:i]))
    for i,v in enumerate(t):
        if re.fullmatch(r'sh\d+[a-z]?',v):
            stems.add('_'.join(t[:i]+t[i+1:]))
            if i>0:stems.add('_'.join(t[:i]+t[i+1:]+[v]))
stems.discard('')
endings.update(numbers)
endings.update('_'+r+s for r,c in roles.items() if c>=3 for s in numbers)
plan('scene','MW4 mission scene crosswalk between dialogue and animation roles',heads,stems,endings)

