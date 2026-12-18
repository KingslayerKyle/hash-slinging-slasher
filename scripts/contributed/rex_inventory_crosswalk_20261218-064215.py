"""MW4 only. Use confirm_plan logs/mw4/inventory.plan --game MODWAR7.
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
# Extract inventory identifiers after the different wrappers used in
# audio, animation, model-independent visuals and HUD icons. Transfer
# color, progress and preview variants as part of the wrapper.
images=held('image')
art=images|held('material')
A=held('sound_alias')
X=held('xanim')
ui=('ui_','icon_','hud_','compass_','loot_','menu_','weapon_')
wrapper=re.compile(r'^(?:wpn_rex|att_rex|veh_rex|rex_mp|rex_head_mp|rex_body_mp|rex_parts|rex_vm|rex_wm|veh9_mil|veh9_civ|weap_rex|wfoly_rex_(?:plr|npc)|veh_rex|rex_eqp|rex_dmz|rex_offh|rex_mp|rex_ks|rex_sp)_')
H=defaultdict(set)
cores=set()
ends=Counter()
for n in images:
    if not n.startswith(ui):continue
    t=n.split('_')
    for i in range(1,min(len(t),7)):
        H['_'.join(t[:i])+'_'].add(t[i])
    for i in range(1,min(4,len(t))):
        ends['_'+('_'.join(t[-i:]))]+=1
for n in art|A|X:
    n=n.rpartition('/')[2]
    m=wrapper.match(n)
    if m:
        t=n[m.end():].split('_')
        for i in range(1,len(t)+1):cores.add('_'.join(t[:i]))
        if len(t)>=2:cores.add('_'.join(t[1:]))
    if n.startswith(ui):
        t=n.split('_')
        for i in range(1,min(len(t),7)):
            if len(H['_'.join(t[:i])+'_'])<2:continue
            for j in range(max(i+1,len(t)-2),len(t)+1):
                cores.add('_'.join(t[i:j]))
labels={h for h,L in H.items() if len(L)>=3}
presentation={x for h in labels if h.startswith('ui_rex_icon_') for x in h.rstrip('_').split('_')[4:5] if x in ('color','bp','prog','showcase','preview','mid','sm','large')}
for h in list(labels):
    if h.startswith('ui_rex_icon_') and h.count('_')==4:
        labels.update(h+v+'_' for v in presentation)
cores.discard('')
print('measured presentation variants',len(presentation))
plan('inventory','MW4 HUD and inventory wrappers over actor, weapon and equipment identifiers',labels,cores,{e for e,c in ends.items() if c>=2})

