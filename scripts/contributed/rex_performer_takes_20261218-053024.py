"""MW4 only. Use confirm_plan logs/mw4/takes.plan --game MODWAR7.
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
# Expand alias takes from actors named in the same scene. Strip only the
# final numeric take, never a mission or shot number. Permit the independent
# foley track on a performer even where only dialogue has been recovered.
aliases=held('sound_alias')
anims=held('xanim')
pat=re.compile(r'rex_(?:[a-z]+_\d{3,4}|esc|nyc|mumbai|dmz|cap)_')
role_tracks=Counter()
numbers=set()
roots=set()
for n in aliases:
    if not pat.match(n): continue
    base,_,num=n.rpartition('_')
    if not num.isdigit() or len(num)>3: continue
    roots.add(base)
    numbers.add('_'+num)
    if num=='01':
        role_tracks[base.split('_')[-1]]+=1
tracks={k for k,c in role_tracks.items() if c>=48}
actors={n.rsplit('_',1)[0] if n.split('_')[-1] in tracks else n for n in roots}
actors.update(n for n in anims if pat.match(n))
actors.update(n.rsplit('_',1)[0] for n in actors.copy() if re.search(r'_sh\d+[a-z]?$',n))
ends=numbers|{'_'+k+j for k in tracks for j in numbers}
print(len(roots),len(actors),len(numbers),len(tracks))
plan('takes','MW4 performer track takes from dialogue and shot animation',{'rex_'},{a[4:] for a in actors|roots},ends)

