"""MW4 only. Use confirm_plan logs/mw4/receiverpair.plan --game MODWAR7.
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
# Split at the listener (plr, npc) rather than a fixed token count.
# Move an entire event from alias to file or let a weapon inherit its
# sibling's receiver and distance variation plus encoded take.
A=held('sound_alias')
S=held('sound_asset')
X=held('xanim')
classes=defaultdict(set)
for n in X|A:
    m=re.match(r'(?:rex_[vw]m|wfoly_(?:rex_)?(?:plr|npc))_([a-z0-9]+)_([a-z0-9]+)_',n)
    if m:classes[m[2]].add(m[1])
heads=set()
actions=set()
tails=set()
takes=set()
folders=set()
labels=set()
variants=set()
assets=[]
for n in S:
    if not n.startswith('rex/wpn/') or '/reloads/' in n or '/reflections/' in n:continue
    path,_,leaf=n.rpartition('/')
    base,dot,enc=leaf.partition('.')
    if not base.startswith(('weap_','wpn_','rex_')):continue
    folders.add(path+'/')
    assets.append(base)
    take=re.search(r'(_\d{1,3})?$',base)
    brk=take.start()
    takes.add(base[brk:]+dot+enc)
    for v in re.finditer(r'_(plr|npc|ext|int|dist|swt|ads|mech|lfe|shot|tail|atmo|fire|sup|far|mid|near|close|loop)(?=_|$)',base):
        tails.add(base[v.start():]+dot+enc)
        actions.add(base[:v.start()])
    m=re.match(r'(weap_rex_|wpn_rex_)([a-z0-9]+)_(.*)',base)
    if m:
        labels.add(m[2])
        heads.add(path+'/'+m[1]+m[2]+'_')
        variants.add(m[3][:len(m[3])-len(take[0])])
for n in A|set(assets):
    if not n.startswith(('weap_','wpn_','rex_wpn_')): continue
    actions.add(n)
    m=re.match(r'(weap_rex_|wpn_rex_)([a-z0-9]+)_(.*)',n)
    if m:
        labels.add(m[2])
        variants.add(m[3])
for gun in labels:
    for cls in classes[gun]:
        folders.add('rex/wpn/'+cls+'_'+gun+'/')
for n in variants:
    for token in n.split('_'):
        if token.isalpha() and len(token)>1:
            actions.add('weap_rex_'+token)
print(len(heads),len(variants),len(folders),len(takes))
if sys.argv[-1]=='folder':
    plan('receiver','MW4 weapon receiver suffixes and alias-derived weapon folders',folders,actions,takes|tails)
else:
    mids=set()
    for v in variants:
        for i in range(1,len(v.split('_'))+1):mids.add('_'.join(v.split('_')[:i]))
    mids.discard('')
    plan('receiverpair','MW4 weapon receiver suffixes paired with folder and muzzle events',heads,mids,takes|tails)

