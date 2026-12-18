"""MW4 only. Use confirm_plan logs/mw4/spoken.plan --game MODWAR7.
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
if sys.argv[-1]=='speakers':
    heads={'dx_sp_'+m+'_'+scene+'_'+actor+'_' for m,scenes in missions.items() for scene in scenes for actor in speakers[m]}-heads
    plan('voices','MW4 speakers projected onto sibling scene codes within one mission',heads,lines,{'_face'})
else:
    plan('spoken','MW4 verified dialogue fragments on captured speaker and scene codes',heads,lines,{'_face'})

