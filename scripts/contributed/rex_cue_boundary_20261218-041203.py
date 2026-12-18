"""MW4 reload audio: connect folder weapon and event stem, then break at
an animation action boundary to let different weapon families lend foley cues.
python contrib/rex_cue_boundary.py
confirm_plan logs/mw4/cue.plan --game MODWAR7 (sound_asset only)
"""
from pathlib import Path
from collections import Counter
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
def main():
    rootdir='rex/wpn/reloads/'
    R=[x for x in held('sound_asset') if x.startswith(rootdir)]
    pairs=set()
    styles=set()
    beginnings=set()
    events=set()
    cues=set()
    actions=re.compile(r'(^|_)(reload|inspect|raise|drop|rechamber|bolt|empty|fast|charge|fire|melee|altmode|check|select|shell|switch)(?=_|$)')
    rx=re.compile(r'^(rex_vm_|wfoly_(?:rex_)?(?:plr|npc)_)([a-z0-9]+)_([a-z0-9]+)_(.+)$')
    for n in R:
        path,_,leaf=n.rpartition('/')
        stem,dot,enc=leaf.partition('.')
        m=rx.fullmatch(stem)
        if not m:continue
        style,cls,gun,ev=m.groups()
        pairs.add((cls,gun))
        styles.add(style)
        beginnings.add(path+'/'+style+cls+'_'+gun+'_')
        for a in actions.finditer(ev):
            events.add(ev[:a.end()])
            cues.add(ev[a.end():]+dot+enc)
    classes={k for k,g in pairs}
    for n in held('xanim')|held('sound_alias'):
        m=rx.fullmatch(n)
        if not m:continue
        style,cls,gun,ev=m.groups()
        if cls not in classes:continue
        for a in actions.finditer(ev):
            pairs.add((cls,gun))
            events.add(ev[:a.end()])
            events.add(re.sub(r'(_\d+)+$','',ev))
    for cls,gun in pairs:
        for style in styles:
            beginnings.add(rootdir+'rex_'+gun+'/'+style+cls+'_'+gun+'_')
    plan('cue','MW4 weapon folder and action boundary foley cues',beginnings,events,cues)
if __name__=='__main__':main()
