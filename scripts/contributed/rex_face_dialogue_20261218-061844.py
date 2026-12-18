"""MW4 only. Use confirm_plan logs/mw4/facecue.plan --game MODWAR7.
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
# Bridge facial clips and spoken aliases. Folder probes take one-
# and two-token mission descriptions from the same capture and try
# compact spellings as well as the original underscores.
X=held('xanim')
A=held('sound_alias')
S=held('sound_asset')
clips={n[:-5] for n in X if n.startswith('dx_sp_') and n.endswith('_face')}
cues={n for n in A if n.startswith('dx_sp_')}
print('observed clips, alias, paired',len(clips),len(cues),len(clips&cues))
if sys.argv[-1]=='folder':
    roots={n.split('/')[0] for n in S if '/' in n and n.startswith(('iw9/','rex/','core/','jup/'))}
    words=set()
    for n in X|A|held('material')|held('image'):
        n=n.rpartition('/')[2]
        if not (n.startswith(('rex_','dx_','sp_','cp_','mp_','ui_rex_','compass_','sat_')) or '_sp_' in n):continue
        t=n.split('_')
        for i in range(len(t)):
            for j in range(i+1,min(len(t),i+2)+1):
                s='_'.join(t[i:j])
                if re.fullmatch('[a-z][a-z0-9_]{1,28}',s):
                    words.update([s,s.replace('_','')])
    dirs={r+'/sp/'+x+'/' for r in roots for x in words}
    encoding={'.'+n.split('.',1)[1] for n in S if '.' in n and '.english' in n}
    plan('dialoguedir','MW4 facial lines with scene-derived mission audio folders',dirs,cues|clips,encoding)
else:
    heads=set()
    lines=set()
    for n in clips|cues:
        t=n.split('_')
        if len(t)<6: continue
        heads.add('_'.join(t[:5])+'_')
        lines.add('_'.join(t[5:]))
    for n in S:
        if '/dx_' in n: lines.add(n.rsplit('/',1)[1].split('.')[0].split('_')[-1])
    plan('facecue','MW4 paired face clips and dialogue labels across speakers',heads,lines,{'_face'})

