"""MW4 only. Use confirm_plan logs/mw4/outfit.plan --game MODWAR7.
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
# Transfer outfit and face components across named campaign performers.
# Keep the style indices attached to the performer before borrowing parts.
M=held('material')
I=held('image')
X=held('xanim')
A=held('sound_alias')
cast=Counter()
for n in X|A:
    if not re.match(r'rex_[a-z]+_\d{3,4}_',n):continue
    v=re.sub(r'_(?:\d+|sh\d+)$','',n).split('_')[-1]
    if v.isalpha() and len(v)>=3:cast[v]+=1
prefixes=set()
uniforms=set()
parts=set()
ends=set()
characters=set()
labels=set()
for n in M|I:
    d,sep,b=n.rpartition('/')
    if not b.startswith(('rex_body_','rex_head_','rex_mp_','rex_parts_','c_t10_','rex_civ_','rex_sp_','civ_','head_','sp_','body_','gear_','parts_','att_rex_')):continue
    t=b.split('_')
    h=d+sep
    p=re.match(r'(rex_(?:(?:body|head)_(?:ai_|sp_|mp_)?(?:hero_|enemy_|dmz_)?|mp_|sp_))([a-z0-9]+)(?:_(\d+_\d+))?_',b)
    if p:
        characters.add(p[2])
        labels.add(h+p[1])
        if p[3]:uniforms.add(p[3]+'_')
        prefixes.add(h+p[0])
    for i in range(2,min(6,len(t))):
        if not t[i-1].isdigit() or t[i-2].isdigit():
            prefixes.add(h+'_'.join(t[:i])+'_')
        for j in range(i+1,min(i+5,len(t))+1):parts.add('_'.join(t[i:j]))
    for i in range(1,min(len(t),4)):
        ends.add('_'+'_'.join(t[-i:]))
print('cast overlap',len(characters&set(cast)),len(characters),len(labels),len(uniforms))
for tag in labels:
    for name in characters|{k for k,v in cast.items() if v>=8}:
        for suffix in uniforms|{''}:
            prefixes.add(tag+name+'_'+suffix)
plan('outfit','MW4 indexed performer outfits and borrowed face and gear parts',prefixes,parts,ends)

