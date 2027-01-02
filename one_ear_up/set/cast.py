"""Who's who. Names come from the captions, faces from the pictures; this joins them.
What a few films taught it, "Jeremiah Johnson" most of all:
- What somebody calls themselves is good at once. What others call them has to be heard twice, a minute apart, or it's only a maybe ("I will call you Caleb" names the listener).
- When somebody gives their own name, whatever we'd been calling them in that scene is struck. (Del Gue was talking about Mad Wolf, and we had him down as Mad Wolf.)
- The screen is described first, by eyes that have never heard of the cast; only then do we ask if we know anybody in it. Shown the faces first, it saw Jeremiah in a bath advert.
- Two pictures of each, once we have them: with the hat and without it.
- Every name keeps the caption that gave it, when, and the still we took the face from, so anybody can look again. One event a line in cast.jsonl, struck ones too."""
import json, os, re, time
import numpy as np
from PIL import Image
import eyes, files, words
OWN = re.compile(r"\bI(?:['’]M| AM) [A-Z]|\bNAME(?:['’]S| IS)?\b|\bCALL(?:ED)? (?:ME|YOU|HIM|HER)\b|\bCALLED\b|\bNAMED\b|^[A-Z][A-Z. ]{2,24}:", re.I); TITLE = re.compile(r'\b(?:MR|MRS|MISS|DR|CAPTAIN|CHIEF|SISTER|AUNT|UNCLE)\b\.? [A-Z]', re.I)
NOBODY = set('woman man boy girl sir madam mister friend pilgrim mother father mama papa mom dad son daughter brother sister baby honey dear everybody somebody nobody god lord jesus santa'.split()) | {w.lower() for w in words.DAYS} | set('today tomorrow snow noel xmas'.split())      # Chrissy was "named after today", and we had a man called Christmas
PLAIN = set('too well yes yeah now look please thanks thank okay sure wait hey right listen here there then maybe really what come good great just this that you him her them have sorry fine hello bye goodbye again even though also still never always course darling sweetheart officer lieutenant sergeant doctor captain'.split())
def why(text, known):
    """2: somebody's being named. 1: a word that might be a name. 0: nothing for us."""
    if OWN.search(text) or TITLE.search(text): return 2
    return int(any(n.lower() in text.lower() for n in known) or any(len(w) > 3 and w.lower() not in words.english() and not re.search(r"(in|ing|s|ed|er|ly)$", w.lower()) for w in re.findall(r"(?<!['’])\b[A-Za-z]+\b(?!['’])", text)))

def twin(a, b):
    """Could these be the same person's name? Johnson and Jeremiah Johnson, yes. Mrs. Johnson and Johnson, no."""
    a, b = a.lower().replace('.', ''), b.lower().replace('.', ''); lady = lambda n: n.split()[0] in ('mrs', 'miss', 'ms', 'aunt', 'sister', 'madam'); rank = {'mr', 'mrs', 'miss', 'ms', 'dr', 'chief', 'captain', 'aunt', 'uncle', 'sister', 'the', 'of', 'old', 'big', 'little'}
    return a == b or lady(a) == lady(b) and bool((set(a.split()) & set(b.split()))-rank-NOBODY)

def alike(a, b):
    """Do two descriptions fit the same person? Hair, clothes and colours, near enough all of them, and nothing that rules it out."""
    a, b = ({w for w in re.findall(r'[a-z]+', x.lower())}-{'the', 'a', 'an', 'in', 'with', 'and', 'of', 'on', 'wearing', 'light', 'dark'} for x in (a, b)); kind = [{'man', 'boy', 'men', 'gentleman'}, {'woman', 'girl', 'lady'}]
    if any(a & kind[i] and b & kind[1-i] for i in (0, 1)): return False
    return len(a & b) >= 3 and len(a & b) >= .7*min(len(a), len(b))

def hailed(name, x):
    """Is somebody called this, to their face, in x? "Which way you headed, Jeremiah?" "Del, come here." Nobody says that to themselves."""
    F = {name.lower()} | {w for w in name.lower().split()[:1] if len(w) > 2 and w not in words.english()}; x = x.lower().replace('’', "'")
    return any(re.search(rf"(?:,|\b(?:oh|hey|hi|hello|well|thanks|thank you))\s+{re.escape(f)}\s*(?=[,.!?-]|$)|(?:^|[.!?-]\s*){re.escape(f)},\s+\w", x) for f in F)

def brief(p):
    """How they look, in a few words: a long one is heavier than the line it's in front of."""
    x = str(p.get('label') or p['photos'][0]['looks']); q = x.split(', '); n = next((i for i in range(len(q), 0, -1) if len(' '.join(q[:i]).split()) <= 7), 1); return re.sub(r'^(?:the|an?) ', '', ', '.join(q[:n]), flags=re.I)

class Cast:
    def __init__(s, folder, title): s.dir, s.title, s.people, s.late, s.spot = folder, title, [], 0.0, {}; os.makedirs(folder+'/cast', exist_ok=True)
    def save(s): files.save(s.dir+'/cast.json', {'title': s.title, 'people': s.people})
    def recall(s, folder, ago=0):
        """The same film, switched off and on again: we haven't forgotten everybody. Times are put on this show's clock, so what came before is less than nothing."""
        s.people = json.load(open(folder+'/cast.json'))['people']
        for y in (y for p in s.people for y in p['names'].values()): y['heard'] = [round(h-ago, 1) for h in y['heard']]; y['said'] = [[round(h-ago, 1), c] for h, c in y['said']]
        for p in s.people: p['hearsay'] = {n: [round(h-ago, 1) for h in H] for n, H in p.get('hearsay', {}).items()}; p.update({'last': round(p['last']-ago, 1)} if 'last' in p else {})      # hearsay keeps the same clock, and so does when they were last seen
        s.save()
    def met(s, t, ago=900):
        """Who's been in it lately, in the words we first had for them, for the eyes to know before they look. Without it every cut's a stranger."""
        return [brief(p) for p in sorted((p for p in s.people if p['photos'] and t-p.get('last', -1e9) < ago), key=lambda p: -p['last'])[:6]]
    @staticmethod
    def called(p):
        """The name we'd use out loud, or None while it's only a maybe."""
        N = [(n, x) for n, x in p['names'].items() if not x.get('struck')]; own = [n for n, x in N if x['own']]
        return own[0] if own else next((n for n, x in N if x.get('reasoned') or max(x['heard'])-min(x['heard']) >= (10 if x.get('label') else 60)), None)
    def known(s): return [(p, n) for p in s.people if (n := s.called(p)) and p['photos']]
    def log(s, **k):
        with open(s.dir+'/cast.jsonl', 'a') as f: f.write(json.dumps(k, ensure_ascii=False)+'\n')
    def meet(s, t, stills, said, proper=None, late=1):
        """Somebody's been named near t. stills: [(when, path)]; said: [(when, words)]."""
        T = lambda x: {'type': 'text', 'text': x}; I = lambda f: {'type': 'image_url', 'image_url': {'url': f}}; P = [p for p in s.people if p['photos']][-8:]
        c = [T(f'You keep the cast list for a television programme, "{s.title}", for somebody who can\'t see it.')]
        for i, p in enumerate(P, 1): c += [T(f"Person {i}, already on the list{' as '+n if (n := s.called(p)) else ''}:")]+[I(eyes.ready(f['file'])) for f in p['photos']]
        c += [T('Now the pictures to work from, with their times. Captions '+('are typed live and run about five seconds late.' if late > 2 else f'run about {late:.0f} seconds late.' if late > 1.4 else 'run about a second either way.'))]+[x for w, f in stills for x in (T(f'Picture at {w:.0f} seconds:'), I(eyes.ready(f)))]
        if any(re.match(r'\[(?:left|middle|right)\]', x) for _, x in said): c.append(T('[left], [middle] or [right] in front of a caption is where the station put it on the screen, which is usually under the one who is talking.'))
        c += [T('Captions:\n'+'\n'.join(f'{w:.0f}: {words.lower(x, proper or {})}' for w, x in said)+"\n\nDoes a caption here give somebody's NAME, and is that person in the pictures? A name said by a person about themselves belongs to the one talking. A name used to call or name "
            "somebody else belongs to the one spoken to or pointed at, never to the one talking. A name in front of a colon is a label: it belongs to whoever says those words. A person can be talking while the picture shows the listener. "
            "Work out who is talking from mouths, who is facing whom, and the sense of the words. If the name is given in another language and in English, use the English (the Swan, not la Cygne).\nAnswer with a JSON list only, one item for each name: {\"name\": , \"caption\": the words that gave it, \"how\": \"says own name\" or \"is called it\" or \"label\" or \"is only talked about\", "
            "\"looks\": how that person looks, face and hair first, in 8 to 15 words, or null if they are not in the pictures, \"at\": the time of the picture that shows their face best, or null, \"side\": \"left\", \"middle\" or \"right\" in that picture, "
            "\"face\": \"close\", \"medium\" or \"far\", \"same_as\": the number of the person already on the list if this is plainly the same face, else null, \"sure\": 0 to 100}. If no name is given, answer [].")]
        m = re.search(r'\[.*\]', eyes.ask(c, 700), re.S)
        try: R = json.loads(m[0]) if m else []
        except ValueError: R = []
        for x in R:
            if isinstance(x, dict): s.take(t, x, dict((int(w), f) for w, f in stills), P)
        s.save(); return R
    def take(s, t, x, stills, P):
        name = re.sub(r"\s+", ' ', str(x.get('name') or '')).strip(' .,!?-'); name = name.title() if name.isupper() or name.islower() else name; how = x.get('how'); own = how == 'says own name' and float(x.get('sure') or 0) >= 75
        if how == 'is only talked about' and x.get('looks') and x.get('face') == 'close' and float(x.get('sure') or 0) >= 80: how = 'is called it'      # "he says she's called the Swan", and there she is
        ev = dict(t=round(t, 1), name=name, how=how, caption=x.get('caption'), looks=x.get('looks'), sure=x.get('sure'))
        def no(w): s.log(**ev, did='not used: '+w)
        if not name or name.lower() in NOBODY or how not in ('says own name', 'is called it', 'label'): return no('nobody we can see is given this name')
        v = s.said(x.get('caption')) if own else None
        if v:                                                                                                 # their own name in their own mouth: the captions were put under somebody, and that's who it is, whoever the eyes liked. ("It's Nick" went to Barney, who was only listening.)
            was = s.called(v); mine = [n for n in v['names'] if twin(n, name)]
            if was and v['names'][was]['own'] and not mine: return no(f'it was {was} talking, and they\'ve told us their name')
            for q in s.people:
                for n in [n for n, y in q['names'].items() if q is not v and twin(n, name) and not y['own']]: q['names'].pop(n)
            n = (mine or [name])[0]; y = v['names'].setdefault(n, {'own': True, 'heard': [], 'said': []}); y['own'] = True; y['heard'].append(t); y['said'].append([round(t, 1), x.get('caption')]); y.pop('struck', None)
            for m, z in v['names'].items():
                if m != n and not z['own'] and max(z['heard']) > t-240: z['struck'] = True
            s.log(**{**ev, 'looks': v['photos'][0]['looks'] if v['photos'] else v.get('label')}, person=v['id'], did=f'plain: {s.called(v)}, by where the words were'); return
        try: at = min(stills, key=lambda w: abs(w-float(x['at']))); sure = float(x.get('sure') or 0)
        except (KeyError, TypeError, ValueError): return no('not in the pictures')
        if not x.get('looks') or x.get('face') == 'far': return no('too far off to know the face again')
        if sure < 65: return no('not sure enough')
        k = str(x.get('same_as')); p = P[int(k)-1] if k.isdigit() and 0 < int(k) <= len(P) else None; alike = lambda q: [n for n, y in q['names'].items() if not y.get('struck') and twin(n, name)]
        q = next((q for q in s.people if alike(q)), None); ev.update(still=os.path.basename(stills[at]), at=at, side=x.get('side'))
        if q and p is not q:
            if p and s.called(p): return no(f'{s.called(p)} is not {name}: two of them can\'t be the same face')
            if own or p is None and any(y['own'] for n, y in q['names'].items() if n in alike(q)) and how == 'label': p = q                     # the same person, looking different
            else: return no('that name is somebody else\'s so far')
        new = p is None
        if new: p = {'id': 1+max([q['id'] for q in s.people], default=0), 'names': {}, 'photos': []}; s.people.append(p)
        was = s.called(p)
        if not own and was and p['names'][was]['own'] and not alike(p):                                     # somebody who's told us their name, called something else: hearsay, until it's heard again (we had the boy's name down as the man's)
            H = p.setdefault('hearsay', {}).setdefault(name, []); H.append(t)
            if max(H)-min(H) < 60: s.log(**ev, person=p['id'], did=f'hearsay, once: {was} may be called this, or it was somebody else'); return
        n = (alike(p) or [name])[0]; y = p['names'].setdefault(n, {'own': False, 'heard': [], 'said': []}); y['heard'].append(t); y['said'].append([round(t, 1), x.get('caption')]); y['own'] |= own; y['label'] = y.get('label') or how == 'label'
        if own:
            for m, z in p['names'].items():
                if m != n and not z['own'] and max(z['heard']) > t-240: z['struck'] = True; s.log(t=round(t, 1), name=m, person=p['id'], did=f'struck: they say they are {n}')
        s.photo(p, at, stills[at], x); now = s.called(p); s.log(**ev, person=p['id'], did=('new, ' if new else '')+(f'plain: {now}' if now != was else 'still a maybe' if not now else f'heard again: {now}' if n == now or n in p['names'] and y['own'] else f'also what {now} is called'))
    def said(s, x):
        """Whoever said these words, by where the captions were put, if we've worked that out."""
        N = lambda x: ' '.join(re.findall(r"[a-z0-9]+", str(x or '').lower())); w = N(re.sub(r"^[A-Za-z. ]{2,24}:", '', str(x or ''))); i = next((i for _, i, y in reversed(getattr(s, 'script', [])) if w and w in N(y)), None)
        return next((p for p in s.people if p['id'] == i), None)
    def photo(s, p, at, still, x):
        """The part of the still they're in. The first one, and then the best one that isn't it."""
        rank = {'close': 2, 'medium': 1}.get(x.get('face'), 1)
        if len(p['photos']) > 1 and p['photos'][1]['rank'] > rank: return
        im = eyes.bare(still); k = {'left': 0, 'middle': 1, 'right': 2}.get(x.get('side'), 1); im = im.crop((k*im.width//4, 0, (k+2)*im.width//4, im.height)); im.thumbnail((440, 440)); f = f"{s.dir}/cast/{p['id']}-{at}.jpg"; im.save(f, quality=90)
        p['photos'] = p['photos'][:1]+[{'file': f, 'at': at, 'looks': x.get('looks'), 'rank': rank}] if not any(q['file'] == f for q in p['photos']) else p['photos']
    def speak(s, turns, still):
        """Who's talking, turn by turn. turns: [{t, text, mid}]; still(t) is the picture then. The station puts the words under whoever says them, so we look there and nowhere else.
        Somebody we haven't met goes on the list by their looks, with that slice of the picture for a face, so they're the same person next time; the name can come later. Gives [who or None]."""
        T = lambda x: {'type': 'text', 'text': x}; I = lambda f: {'type': 'image_url', 'image_url': {'url': f}}; K = sorted((p for p in s.people if p['photos']), key=lambda p: -p.get('last', -1e9))[:7]; c = []
        for i, p in enumerate(K, 1): c += [T(f"Person {i}, {s.called(p) or p.get('label') or p['photos'][0]['looks']}:")]+[I(eyes.ready(f['file'])) for f in p['photos'][-2:]]
        c += [T('A conversation on television. For each turn you get the part of the picture where the captions were put, which is where the one talking is. Whoever is in that part, and most in the middle of it, is the one talking.')]
        for i, x in enumerate(turns, 1): c += [T(f'Turn {i}'+(': (the words filled the line, so this is the whole picture; it may be the same person as the turn before, or not)' if x.get('mid') is None else ':')), I(eyes.part(still(x['t']-s.late+.8), x.get('mid'))), T(f'"{x["text"]}"')]
        c += [T('For each turn, who is talking? If it is plainly one of the numbered people, the same face and hair, give their number. Otherwise three to six words for how they look, by hair, clothes or age, such as "the woman in the striped hat": '
            'the same words for the same person every time, and different people kept apart. If that part of the picture has nobody in it, work it out from the other turns, or say null. A name inside a turn is nearly always somebody else\'s, not the talker\'s. '
            'Answer with a JSON list only: {"turn": number, "person": number or null, "who": words or null, "face": "close", "medium", "far" or "none", "sure": 0 to 100}.')]
        m = re.search(r'\[.*\]', eyes.ask(c, 60*len(turns)+80), re.S); out = [None]*len(turns); new = {}
        try: R = json.loads(m[0]) if m else []
        except ValueError: R = []
        S = [0]*len(turns)
        for x in R:
            try: i, sure, k = int(x['turn'])-1, float(x.get('sure') or 0), str(x.get('person'))
            except (KeyError, TypeError, ValueError, AttributeError): continue
            if not 0 <= i < len(turns) or sure < 75: continue
            w = re.sub(r'[{}:"]', '', str(x.get('who') or '')).strip(' .'); u = turns[i]
            if k.isdigit() and 0 < int(k) <= len(K): p = K[int(k)-1]
            elif w and w.lower() not in ('null', 'none', 'unknown') and len(w.split()) < 10:
                p = new.get(w.lower()) or next((q for q in reversed(s.people) if q.get('label') and alike(w, q['label']) and u['t']-q.get('last', -1e9) < 900), None)      # the same words for the same clothes, a few minutes on: that's them
                if p is None:
                    p = new[w.lower()] = {'id': 1+max([q['id'] for q in s.people], default=0), 'names': {}, 'photos': [], 'label': w}; s.people.append(p); s.log(t=round(u['t'], 1), person=p['id'], looks=w, did='somebody new is talking')          # on the list at once, face or no face: two people had the same number (Nick, and the man in the cage)
                    if x.get('face') in ('close', 'medium') and u.get('mid') is not None:
                        f = f"{s.dir}/cast/{p['id']}-{int(u['t'])}.jpg"; eyes.slice(still(u['t']-s.late+.8), u['mid']).save(f, quality=90); p['photos'] = [{'file': f, 'at': int(u['t']), 'looks': w, 'rank': 2 if x['face'] == 'close' else 1}]
            else: continue
            p['last'] = u['t']; out[i] = p; S[i] = sure
        for i, p in enumerate(out):                                                                                  # called by that name in their own turn: then it's the other one, if there's only one other, or we don't know
            if p and any(hailed(n, turns[i]['text']) for n, y in p['names'].items() if not y.get('struck') and (y['own'] or n == s.called(p))):
                q = {z['id']: z for z in out if z and z is not p}; out[i] = next(iter(q.values())) if len(q) == 1 else None
                s.log(t=round(turns[i]['t'], 1), person=p['id'], caption=turns[i]['text'][:90], did=f"not the one talking: that's their own name. {'So person '+str(out[i]['id']) if out[i] else 'Nobody put to it'}")
        for i in range(1, len(out)):                                                                                 # the station moved the words, so it isn't the same one twice: keep the surer
            if out[i] and out[i] is out[i-1] and not turns[i].get('loose') and turns[i].get('mid') is not None and turns[i-1].get('mid') is not None and abs(turns[i]['mid']-turns[i-1]['mid']) > .15: out[i if S[i] <= S[i-1] else i-1] = None
        s.script = (getattr(s, 'script', [])+[(u['t'], p['id'] if p else None, u['text']) for u, p in zip(turns, out)])[-45:]; s.reason(); s.save(); was = None
        out = [None if p and u.get('mid') is None and (p is not q or u.get('loose') and not u.get('stay')) else p for u, p, q in zip(turns, out, [None]+out)]              # words that sit nowhere: good enough to say it's still the same one, not to say it's another (two of three were wrong)
        for u, p in zip(turns, out):                                                                                 # a row for each of them; loose words stay with the one before if it's the same person, and otherwise start a row of their own, with nobody's name on it if we can't tell
            if u.get('loose') and p is not was or u.get('loose') and p is None: u['more']['turn'] = True
            if p and (p is not was or not u.get('loose')): u['more']['who'] = s.called(p) or brief(p)
            was = p
        return [(s.called(p) or brief(p)) if p else None for p in out]
    def reason(s):
        """Names, worked out from who says them to whom. Whoever says "I'm sorry, Chrissy" isn't Chrissy; the one who spoke just before, or answers, probably is. Added up over a scene it comes out by itself,
        and it's added up afresh each time, so an early mistake doesn't stick. The model's only asked which words are names."""
        P = {p['id']: p for p in s.people}; H = {}; N = len(s.script)
        for k, (t, who, x) in enumerate(s.script):
            for w in {m.lower() for m in re.findall(r"(?:^|[,.!?-] *|\b(?:oh|hey|hi|hello|well|no|yes|and|thanks|thank you),? )([A-Za-z][a-z'’]{2,})(?=[,.!?]|$)", x, re.I)}: H.setdefault(w, []).append(k)
        H = {w: K for w, K in H.items() if len(K) > 1 and w not in NOBODY and w not in PLAIN}; s.names = getattr(s, 'names', {}); ask = [w for w in H if w not in s.names]
        if ask:                                                                                                      # never one word by itself: alone, a small model says yes to anything, cheese included
            q = 'These words were called out in the talk on a television programme. Which of them are the names of people? Answer with a JSON list of only those that are names: '+json.dumps(['margaret', 'sandwich', 'whoa', *ask, 'henry', 'weather', 'goodness']); m = re.search(r'\[.*?\]', eyes.ask([{'type': 'text', 'text': q}], 120), re.S)
            try: yes = {str(w).lower() for w in json.loads(m[0])} if m else set()
            except ValueError: yes = set()
            s.names.update({w: w in yes for w in ask})
        got = {}
        for w, K in H.items():
            if not s.names.get(w): continue
            V = {}
            for k in K:
                a = s.script[k][1]
                if a is not None: V[a] = V.get(a, 0)-3
                for step in (-1, 1):
                    b = next((s.script[z][1] for z in range(k+step, k+4*step, step) if 0 <= z < N and s.script[z][1] not in (None, a)), None)
                    if b is not None: V[b] = V.get(b, 0)+1
            R = sorted(((v, i) for i, v in V.items() if i in P), reverse=True)
            if R and R[0][0] >= 2 and (len(R) < 2 or R[0][0]-R[1][0] >= 2): got[w] = (R[0][1], R[0][0], K)
        for w, (i, v, K) in list(got.items()):
            if any(z != w and got[z][0] == i and (got[z][1], z) > (v, w) for z in got): got.pop(w)                        # one person, one name, the likelier
        for p in s.people:
            for n in [n for n, y in p['names'].items() if y.get('reasoned') and not y['own'] and got.get(n.lower(), (None,))[0] not in (None, p['id'])]: p['names'].pop(n); s.log(t=round(s.script[-1][0], 1), name=n, person=p['id'], did='taken back: the talk points to somebody else now')
        for w, (i, v, K) in got.items():
            p, n = P[i], w.title()
            if any(twin(n, m) for m in p['names']) and s.called(p) or any(y['own'] for y in p['names'].values()) or any(q is not p and any(y['own'] and twin(m, n) for m, y in q['names'].items()) for q in s.people): continue
            p['names'][n] = {'own': False, 'reasoned': True, 'heard': [s.script[k][0] for k in K], 'said': [[round(s.script[k][0], 1), s.script[k][2][:90]] for k in K][:6]}
            s.log(t=round(s.script[-1][0], 1), name=n, person=i, how='worked out from who says it to whom', caption=[s.script[k][2][:60] for k in K][:6], score=v, did=f'plain: {n}')
    def really(s, p, n, w, stills):
        """One question about one person: is that really them? Hair first, because a bald man doesn't come back with braids."""
        T = lambda x: {'type': 'text', 'text': x}; I = lambda f: {'type': 'image_url', 'image_url': {'url': f}}
        c = [T('First, somebody we know:')]+[I(eyes.ready(f['file'])) for f in p['photos']]+[T('Now what is on the screen:')]+[I(eyes.ready(f)) for f in stills]+[T(f'Somebody thinks "{w}" on the screen is the person in the first picture{"s" if len(p["photos"]) > 1 else ""}. Look at each of them and compare. '
            'Hats, clothes, light and distance can change; whether they are bald, the colour and length of their hair, their age and the shape of the face mostly can\'t, and a beard can come or go only slowly. '
            'Answer with JSON only: {"first": hair, beard and face of the person we know, "screen": hair, beard and face of the one on the screen, "against": anything that says they are two different people, or null, "same": true or false}.')]
        m = re.search(r'\{.*\}', eyes.ask(c, 200), re.S)
        try: x = json.loads(m[0]) if m else {}
        except ValueError: x = {}
        if x.get('same') is not True: s.log(name=n, person=p['id'], looks=x.get('screen'), did=f'looked twice: not {n}. {x.get("against") or ""}'[:200])
        return x.get('same') is True
    def name(s, line, stills):
        """The line, with the names of those we plainly know put in. Gives (line, names used)."""
        K = s.known()[-8:]
        if not K or not line: return line, []
        T = lambda x: {'type': 'text', 'text': x}; I = lambda f: {'type': 'image_url', 'image_url': {'url': f}}; c = []
        for i, (p, n) in enumerate(K, 1): c += [T(f'Person {i}:')]+[I(eyes.ready(f['file'])) for f in p['photos']]
        c += [T('Now what is on the screen:')]+[I(eyes.ready(f)) for f in stills]+[T(f'Somebody described the screen like this: "{line}"\nAre any of the numbered people plainly on the screen? Go by face, hair, beard, age and build; clothes, hats and light can change. Many people here will be strangers. '
            'Answer with a JSON list only: {"person": number, "words": the few words in that sentence that stand for that person and nothing they do, such as "a bald man" or "he", copied letter for letter, "why": what about the face matches, in a few words, "sure": 0 to 100}. Leave out anybody you are not sure of. If nobody matches, answer [].')]
        m = re.search(r'\[.*\]', eyes.ask(c, 300), re.S); used = []
        try: R = json.loads(m[0]) if m else []
        except ValueError: R = []
        for x in sorted((x for x in R if isinstance(x, dict)), key=lambda x: -float(x.get('sure') or 0)):
            w = str(x.get('words') or '').strip(' .,;'); k = str(x.get('person'))
            if float(x.get('sure') or 0) < 80 or not k.isdigit() or not 0 < int(k) <= len(K) or not 1 < len(w) or len(w.split()) > 9: continue
            n = K[int(k)-1][1]; i = re.search(r'(?<!\w)'+re.escape(w)+r'(?!\w)', line)
            if n in used or not i: continue
            q = K[int(k)-1][0]
            place = np.asarray(Image.open(stills[-1]).convert('RGB').resize((32, 18), Image.BOX)).astype(np.float32)
            if (time.time()-q.get('seen', 0) > 90 or eyes.far(place, s.spot.get(q['id'])) > 20) and not s.really(q, n, w, stills): continue      # back after a while, or somewhere else? Look twice. (A Crow warrior on a white horse was Del Gue for a moment. And a presenter was on trust for ninety seconds, so he was on the violin too)
            s.spot[q['id']] = place
            line = line[:i.start()]+n+("'s" if w.lower() in ('his', 'her') else '')+line[i.end():]; used.append(n); K[int(k)-1][0]['seen'] = time.time()
        return line, used
