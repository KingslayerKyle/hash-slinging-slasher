"""MW4 only. Use confirm_plan logs/mw4/modefolder.plan --game MODWAR7.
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
# Weapon mode folders sometimes inherit a shorter base code while
# the file has a longer weapon ID. Try suffixes that extend real codes
# and move the variant marker to its own directory when observed.
A=held('sound_alias')
S=held('sound_asset')
X=held('xanim')
guns=defaultdict(set)
for n in X|A:
    m=re.match(r'(?:rex_[vw]m|wfoly_(?:rex_)?(?:plr|npc))_([a-z0-9]+)_([a-z0-9]+)_',n)
    if m: guns[m[2]].add(m[1])
dirs=set()
events=set()
labels=set()
tails=set()
bases=set()
subdirs=set()
for n in S:
    path,_,leaf=n.rpartition('/')
    if not path.startswith('rex/wpn/') or '/reflections' in path or '/reloads' in path: continue
    d=path.split('/')
    bases.add(d[2])
    if len(d)==4: subdirs.add(d[3])
    n,_,codec=leaf.partition('.')
    m=re.fullmatch(r'weap_rex_([a-z0-9]+)_(.+)',n)
    if not m: continue
    labels.add(m[1])
    t=m[2].split('_')
    for i in range(1,len(t)+1):
        events.add('_'.join(t[:i]))
        if i<len(t): tails.add('_'+'_'.join(t[i:])+'.'+codec)
    tails.add('.'+codec)
for n in A:
    m=re.fullmatch(r'weap_rex_([a-z0-9]+)_(.+)',n)
    if m:
        labels.add(m[1])
        events.add(m[2])
modes={b[len(a):] for b in labels for a in labels if b.startswith(a) and len(a)>=4 and b!=a}
for weapon in labels:
    for cls in guns[weapon]:bases.add(cls+'_'+weapon)
# Only carry short variants when a real weapon family can supply their code.
for base in bases:
    code=base.split('_')[-1]
    if not any(l.startswith(code) or code.startswith(l) for l in labels):continue
    for sub in subdirs|modes|{''}:
        d='rex/wpn/'+base+'/'+(sub+'/' if sub else '')
        for label in labels:
            if label.startswith(code) or code.startswith(label) or sub=='apex' or (label in guns and label==sub):
                dirs.add(d+'weap_rex_'+label+'_')
print(len(bases),len(subdirs),len(labels),len(modes))
plan('modefolder','MW4 weapon mode directory versus extended weapon code',dirs,events,tails)

