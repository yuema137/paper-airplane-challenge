"""Stunt highlights come from the same per-throw event evidence as the viewer."""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = 'https://yuema137.github.io/paper-airplane-challenge'
REPO = 'https://github.com/yuema137/paper-airplane-challenge'
EVENTS = ['Full roll', 'Horizontal orbit', 'Vertical loop', 'Inverted flight', 'S-shaped flight']
GROUPS = [
    ['Distance','Target landing','Full roll'],
    ['Hang time','Clear the fence and land','Horizontal orbit'],
    ['Gentle throw','Single hoop','Vertical loop'],
    ['Soft landing','Thread three hoops','Inverted flight'],
    ['Low flight','Boomerang','S-shaped flight'],
    ['Straight flight','Single arch','Wave'],
]
LABELS = {'Clear the fence and land':'Fence landing', 'S-shaped flight':'S-turns'}

def performances(data, community):
    for key,row in data['records'].items():
        yield key,row,row['details']
    for row in community:
        issue=row['issue']
        path=ROOT/'reviewed'/str(issue)/'awards.json'
        if not path.is_file():
            continue
        a=json.loads(path.read_text())
        if (a['status']!='scored' or a['nominal_input_sha256']!=row['input_sha256']
            or a['protocol']!=data['protocol'] or a['seed']!=data['seed'] or a['trial_count']!=5
            or row['verified'] is not True or row['kit_sha256']!=data['competition_kit_sha256']):
            raise ValueError(f'Unbound award record for issue {issue}')
        yield None,row,a['projects']

def tally(data, entries):
    rules=next(iter(data['records'].values()))['details']
    board={k:[] for k in rules}
    if set(board)!={x for group in GROUPS for x in group}:
        raise ValueError('Medal catalogue changed')
    for key,row,projects in entries:
        if projects.keys()!=rules.keys():
            raise ValueError('Incomplete project list')
        for name,d in projects.items():
            trials=d['trials']
            hits=[t for t in trials if t['target_met']]
            ref=rules[name]
            if ([t['trial'] for t in trials]!=[1,2,3,4,5] or
                [t['trial'] for t in hits]!=d['hit_trials'] or len(hits)!=d['hit_count'] or
                any(d[k]!=ref[k] for k in ['pilot','required_hits','direction']) or
                d['awarded']!=(not ref['pilot'] and len(hits)>=ref['required_hits'])):
                raise ValueError(f'Inconsistent results for {name}')
            if not hits:
                continue
            sign=1 if ref['direction']=='max' else -1
            best=max(hits,key=lambda t:sign*t['value'])
            v=best['value']
            if not math.isfinite(v) or v<0 or d['best_trial']['trial']!=best['trial'] or d['best_trial']['value']!=v:
                raise ValueError('Invalid single-flight result')
            if name in EVENTS and abs(math.fsum(e['value'] for e in best['events'])-v)>1e-9:
                raise ValueError('Event total differs from flight')
            board[name].append((v,len(hits),best['trial'],key,row))
    return rules,board

def medal(name):
    path='assets/medals/'+name.lower().replace(' ','-')+'.svg'
    if not (ROOT/path).is_file():
        raise ValueError(path)
    return f'<img src="{path}" width="40" alt="">'

def render_stunts(data,community):
    rules,board=tally(data,performances(data,community))
    lines=['## Stunt highlights', '',
        'Best single throw per setting. Counts never carry over between throws. Select a result to watch the flight or open its review. **E** marks experimental events that do not award medals.', '',
        '| Event | 1st | 2nd | 3rd |','|:---|:---|:---|:---|']
    for name in EVENTS:
        label=LABELS.get(name,name)
        cells=[f'{medal(name)} **{label}**'+(' · E' if rules[name]['pilot'] else '')]
        ranked=sorted(board[name],key=lambda x:-x[0])
        if not ranked:
            cells.append('[Set the first record](https://github.com/yuema137/paper-airplane-challenge/issues/new?template=00-enter.yml)')
        for value,hits,n,key,row in ranked[:3]:
            plane=row['name']
            if key:
                plane=f'[{plane}](assets/guides/{row["cover"]}.pdf)'
                url=f'{SITE}/flight.html?run={key}&trial={n-1}'
                if name in ('S-shaped flight','Horizontal orbit'):
                    url+='&view=top&framing=all'
                if name=='Vertical loop':
                    url+='&framing=all'
                credit=f"{row['elevation']:g}°"
            else:
                url=f"{REPO}/issues/{row['issue']}"
                credit='@'+row['author']
            unit='S-turn' if name=='S-shaped flight' else 'turn'
            score=f'{value:.2f} s' if name=='Inverted flight' else f'{value:g} {unit}'+('s' if value!=1 else '')
            cells.append(f'**[{score}]({url})**<br>{plane} · {credit}<br>Throw {n} · {hits}/5 hits')
        lines.append('| '+' | '.join(cells+['—']*(4-len(cells)))+' |')
    lines+=['','Angles show the throw elevation. Inverted time adds upside-down intervals within one qualifying flight. Ties are displayed in entry order.','','## Medal collection','',
        'The counter shows the most successful throws in any one set of five. A **5/5** target needs five successes from that same setting. [Explore the illustrated rules]('+SITE+'/#stunts).','',
        '| Flight performance | Precision & returns | Aerobatics & skywriting |','|:---:|:---:|:---:|']
    for group in GROUPS:
        cells=[]
        for name in group:
            d=rules[name]
            best=max((x[1] for x in board[name]),default=0)
            progress=f'Best {best}/5'
            if best:
                _,_,n,key,row=next(x for x in board[name] if x[1]==best)
                url=f'{SITE}/flight.html?run={key}&trial={n-1}' if key else f"{REPO}/issues/{row['issue']}"
                progress=f'[{progress}]({url})'
            tag='Experimental' if d['pilot'] else ('Earned' if best>=d['required_hits'] else 'Open')
            target=' · needs 5/5' if d['required_hits']==5 else ''
            cells.append(f'{medal(name)}<br>**{LABELS.get(name,name)}**<br>{tag}{target}<br>{progress}')
        lines.append('| '+' | '.join(cells)+' |')
    lines += ['', '### Community bonus', '',
              medal('Big Loop')+' **[Big Loop](COMMUNITY.md#big-loop)** · Close a loop in the best-fitting vertical view. Even its narrowest span must exceed **20 cm**. One throw can earn both loop medals.']
    return '\n'.join(lines)
