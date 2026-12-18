"""MW4 only. Use confirm_plan logs/mw4/window.plan --game MODWAR7.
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
# Infer recurring spoken fragments from public, source-verified filenames.
# The MW4 mission and speaker codes are taken only from the target capture.
# Pass 'speakers' for the second projection across scenes in the same mission.
import snapshot
clips=held('xanim')
aliases=held('sound_alias')
D={x for x in aliases if x.startswith('dx_sp_')}
D.update(x[:-5] for x in clips if x.startswith('dx_sp_') and x.endswith('_face'))
heads=set()
lines=set()
missions=defaultdict(set)
speakers=defaultdict(set)
for n in D:
    t=n.split('_')
    if len(t)<6:continue
    heads.add('_'.join(t[:5])+'_')
    missions[t[2]].add(t[3])
    speakers[t[2]].add(t[4])
    lines.add('_'.join(t[5:]))
for table in ('fnv1a_xanims_v2','fnv1a_soundbanks_aliases_v2','fnv1a_xsounds_v2'):
    path=Path(snapshot.settings.tables_csv())/(table+'.csv')
    with path.open(encoding='utf8',errors='replace') as f:
        # Skip records outside dialogue before restoring their spelling.
        for n in snapshot.database_names(table,(r for r in f if 'dx_' in r.lower())):
            leaf=re.split('[./]',n.lower().replace(chr(92),'/'))
            for name in leaf:
                if not name.startswith('dx_'):continue
                t=name.removesuffix('_face').split('_')
                if len(t)<6:continue
                for v in t[5:]:
                    if 2<=len(v)<=24 and v.isascii() and any(c.isalpha() for c in v):
                        lines.add(v[:20])
                        lines.add(v.split('-')[-1][:20])
lines.discard('')
# Short spoken fragments often recur at both ends of a line. Count each
# distinct source once so duplicated language or platform rows add no weight.
# In a held-out measurement, the single best fixed cut was after byte six.
fronts=Counter()
backs=Counter()
for line in lines:
    if not line.isascii() or not line.isalpha():continue
    for i in range(2,len(line)-1):
        fronts[line[:i]]+=1
        backs[line[i:]]+=1
left={f for f,v in fronts.items() if v>=3 or f in lines}
right={b for b,v in backs.items() if v>=3 or b in lines}
for line in lines:
    if not line.isascii() or not line.isalpha():continue
    if len(line)<=10:left.add(line);right.add(line)
    if len(line)>7:
        left.add(line[:6])
        right.add(line[6:])
# Rebuild the baseline as above, then test the missing phrase endings
# exposed by repeated *internal* windows. A repeated substring counts once
# per independent source line. Retain short MW4-only dialogue endings too.
target={n.split('_')[-1] for n in D}
windows=Counter()
for line in lines:
    if line.isascii() and line.isalpha():
        windows.update({line[i:i+width] for width in range(3,13) for i in range(len(line)-width+1)})
for line in target:
    if line.isalpha():
        left.update(line[:i] for i in range(2,min(13,len(line)+1)))
fresh={w for w,n in windows.items() if n>=4}
fresh.update(line[-i:] for line in target if line.isalpha() for i in range(2,min(14,len(line)+1)))
fresh.difference_update(right)
print(len(left),len(fresh))
plan('window','MW4 dialogue with internal fragments as previously untested endings',heads,left,fresh)

