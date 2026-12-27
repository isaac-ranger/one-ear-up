"""What's written down, and how it reads. The recorder keeps every line as it came; names, capitals and paragraphs are put right here, when it's read."""
import difflib, functools, re
W = lambda s: re.findall(r"[a-z0-9']+", s.lower().replace('’', "'"))
def fresh(prev, new):
    """Captions that roll up repeat what's already on the screen: keep only what's new."""
    p, n = prev.split(), new.split()
    for k in range(min(len(p), len(n)), 0, -1):
        if p[-k:] == n[:k]: return ' '.join(n[k:])
    return new
ROW = re.compile(r'\{\\an7\}\{\\pos\((\d+),(\d+)\)\}'); LABEL = re.compile(r"^(?:[-—] ?)?((?:[A-Z][\w.'’]*)(?: (?:[A-Z#0-9][\w.'’]*|and|of|the)){0,4}): ?(?=\S)")
def starts_turn(row):
    """New recordings carry the decoder's flag. Older ones kept labels and dialogue dashes in the text."""
    if row['kind'] != 'said': return False
    text = row['text']
    return bool(row.get('turn') or speaker_label(text) or re.match(r'^(?:>>|[—–]|-\s)\s*\S', text))

def speaker_label(text):
    """Treat a clock such as “At 8:30” as dialogue, even when its first word is capitalized."""
    text = re.sub(r'^(?:>>|[—–]|-\s)\s*', '', text)
    match = LABEL.match(text)
    return match if match and not re.match(r'\d:\d', text[match.end(1)-1:]) else None
def rows(text):
    """The rows of one caption, each with the column it starts in (0 to 31). The station chooses that column."""
    P = ROW.split(text); out = []
    for i in range(1, len(P)-2, 3):
        t = re.sub(r'\{[^}]*\}', '', P[i+2]).replace('\\N', '').replace('\\h', ' ').rstrip()
        if t.strip(): out.append((round((int(P[i])-38)/9.6)+len(t)-len(t.lstrip()), re.sub(r'\s+', ' ', t.strip())))
    return out
class Torn:
    """We nearly always come in halfway through a caption. The bit of it we caught is left out, and it goes on being left out for as long as it's on the screen: it hangs about under the next one, on the wrong row."""
    def __init__(s): s.bits = None; s.t = 0
    def without(s, t, R):
        if s.bits is None and R: s.bits = set(); s.t = t
        if s.bits is not None and R and t < s.t+.1: s.bits |= {x for _, x in R}
        elif s.bits and not any(x in s.bits for _, x in R): s.bits = set()
        return [(c, x) for c, x in R if x not in (s.bits or ())]
def side(R):
    """Where the words sit: 0 hard left, 1 hard right, None when they fill the line and so say nothing."""
    a = min(c for c, _ in R); w = max(c+len(t) for c, t in R)-a; return None if w > 28 else round(min(1, a/max(1, 32-w)), 2)
def middle(R):
    """The middle of the words, 0 to 1 across the picture, or None when they fill it."""
    a = min(c for c, _ in R); w = max(c+len(t) for c, t in R)-a; return None if w > 25 else round(.08+.84*(a+w/2)/32, 3)
def turns(R):
    """One caption can hold two people: [rows, rows]. A dash, two arrows, a name with a colon, or a row that starts somewhere else altogether."""
    out = []
    for c, t in R:
        if out and not (re.match(r'(?:-|—|>>)\s*\S', t) or LABEL.match(t) or abs(c-out[-1][-1][0]) >= 9 and len(t) < 20): out[-1].append((c, t))
        else: out.append([(c, t)])
    return out
def moved(a, b): return a is not None and b is not None and abs(a-b) >= .3
where = lambda x: '' if x is None else 'left' if x <= .25 else 'right' if x >= .75 else 'middle'
def alone(seen, near):
    """The narrator's line without the talking that leaked into it: a sentence that's in the captions right there isn't hers."""
    talk = ' '.join(W(' '.join(near))); keep = [s for s in re.split(r'(?<=[.!?])\s+', seen) if W(s) and not (' '.join(W(s)) in talk or difflib.SequenceMatcher(None, ' '.join(W(s)), talk).find_longest_match().size > .85*len(' '.join(W(s))) and len(W(s)) > 2)]
    return ' '.join(keep)
def agree(a, b):
    """Two hearings of the same scrap: do they say the same thing?"""
    a, b = W(a), W(b); return bool(a) and sum(w in b for w in a) >= .7*len(a)
@functools.lru_cache(1)
def english():
    """The machine's own list of ordinary words. Without one we can't tell a name from a word, so names and spelling are left as they came."""
    try: return {w.strip().lower() for w in open('/usr/share/dict/words') if w[:1].islower()}
    except OSError: return set()
def sound(w):
    w = re.sub(r"'s$|[^a-z]", '', w.lower().replace('’', "'")); w = re.sub(r'^(gn|kn)', 'n', w); w = re.sub(r'c(?=[eiy])', 's', w) if 'cc' not in w else w
    w = re.sub(r'ch|ck|cc|c|q', 'k', w); w = w[:1]+re.sub(r'[aeiouyhw]', '', w[1:]); return re.sub(r'(.)\1+', r'\1', w)
def names(lines):
    """The show's own names, from the captions: speakers' labels, and capitals in the middle of a sentence."""
    out = {}
    for l in lines:
        if l['kind'] == 'sign' and not l['text'].startswith('the set went'):                   # the title knows some of them too: Jeremiah, not jeremiah
            for w in re.findall(r"[A-Z][a-z]{2,}", l['text']): out.update({w: out.get(w, 0)+1} if english() and w.lower() not in english() and w != 'Christmas' else {})
        if l['kind'] != 'said': continue
        t = l['text']; found = [x.title() for x in re.findall(r"\b([A-Z][A-Z.' ]{2,24}):", t)] + (re.findall(r"(?<=[a-z,] )([A-Z][a-z]{2,})\b", t)+re.findall(r"\b([A-Z][a-z]{3,}),? (?:no|stay|stop|come)\b", t) if re.search('[a-z]{3}', t) else [])
        for n in found:
            for w in n.split():
                if len(w) > 2 and w.lower() not in ('man', 'woman', 'boy', 'girl', 'all', 'both', 'narrator', 'the', 'and'): out[w] = out.get(w, 0)+1
    return out
def spell(text, known):
    if not english(): return text
    def one(m):
        w = m[0]
        if w in known or w.lower() in english() or len(w) < 4: return w
        best = max(known, key=lambda k: (sound(k) == sound(w), difflib.SequenceMatcher(None, k.lower(), w.lower()).ratio()), default=None)
        return best if best and (sound(best) == sound(w) or difflib.SequenceMatcher(None, best.lower(), w.lower()).ratio() >= .7) else w
    return re.sub(r"\b[A-Z][a-z]+\b", one, text)
def lower(text, proper):
    """Captions in capitals, brought down to a speaking voice. A caption is often a few words out of the middle of a sentence, so sentences get their capitals
    only once the pieces are joined (sentence)."""
    if re.search('[a-z]{2}', text) or not re.search('[A-Z]{3}', text): return text
    def one(m):
        w = m[0]; l = w.lower().replace('’', "'").replace('‘', "'"); stem = re.sub(r"'.*", '', l)
        if stem in proper: return proper[stem]+w[len(stem):].lower()
        if stem == 'i': return 'I'+w[1:].lower()
        if stem.endswith('in') and text[m.end():m.end()+1] in ('’', "'") and (stem+'g' in english() or stem[:-2] in english() or stem[:-2]+'e' in english() or stem[:-3] in english()): return w.lower()      # starvin', goin': nobody's name
        if stem.title() in DAYS or stem in ('santa', 'american', 'english', 'spanish', 'french', 'america'): return w.title() if "'" not in l else stem.title()+w[len(stem):].lower()
        if english() and len(stem) > 2 and stem not in english() and not any(stem.endswith(e) and stem[:-len(e)] in english() for e in ('s', 'es', 'ed', 'd', 'ing', 'er', 'ly')) and not (stem.endswith('ing') and stem[:-3]+'e' in english()):
            return (stem.upper() if not re.search('[aeiouy]', stem) else stem.title())+w[len(stem):].lower()
        return w.lower()
    return re.sub(r"[A-Za-z]+(?:['’‘][A-Za-z]+)*", one, text)
def sentence(t): return re.sub(r'(^[^A-Za-z]{0,4}|\n[^A-Za-z]{0,4}|[.!?]["”]?\s+(?:[-—♪(]\s*)?|: |— |:\} )([a-z])', lambda m: m[1]+m[2].upper(), t)
DAYS = set('Christmas Thanksgiving Hanukkah Kwanzaa Easter Halloween Monday Tuesday Wednesday Thursday Friday Saturday Sunday January February March April May June July August September October November December Mom Dad Mama Papa Okay English Spanish American'.split())
mm = lambda t: '%d:%02d' % divmod(int(max(0, t)), 60)
def happens(l):
    """When to look, for a line. The narrator says a thing just before it happens, so it's on the screen about where she stops talking: a third of a second a word
    A face goes with the start of what it says, and our own guess was made from one still."""
    return l['t']+(.35*len(W(l['text'])) if l['kind'] == 'seen' else 0)
def aside(t):
    """A station's own [door slams] goes in (round ones), so it isn't taken for the narrator; and [nurse] in front of a speech is who's speaking."""
    t = re.sub(r"^\[([^\]]{2,24})\] (?=\S)", lambda m: m[1][:1].upper()+m[1][1:]+': ' if len(m[1].split()) < 4 and (m[1][:1].isupper() or not re.search(r'(ing|s|ly)$', m[1].split()[0])) else m[0], t)
    return t.replace('[', '(').replace(']', ')')
def brand(text):
    """Who's selling, out of our own line about it, or None if we couldn't tell."""
    if text.startswith(('something', 'the station')): return None
    x = re.split(r': |(?<!\bSt)(?<!\bDr)(?<!\bMr)(?<!\bMrs)\. (?=[A-Z])|, | adverts?\b| commercials?\b', re.sub(r'^(?:an?|the) ', '', text), maxsplit=1)[0].strip(' .:'); x = re.sub(r'\.(?:org|com|net)$', '', x)
    return x if 0 < len(x.split()) < 8 else None
def brands(rows):
    """Everybody in a break, once each: LoveShriners.org and LoveShriners are the same people."""
    out = []; key = lambda x: re.sub('[^a-z0-9]', '', x.lower())
    for x in filter(None, (brand(l['text']) for l in rows if not l.get('said'))):
        i = next((i for i, y in enumerate(out) if key(x) in key(y) or key(y) in key(x) or difflib.SequenceMatcher(None, key(x), key(y)).find_longest_match().size > 7), None)
        if i is None: out.append(x)
        elif len(x) < len(out[i]): out[i] = x
    return out
def breaks(lines):
    """The adverts, a break at a time: [[line, line, ...], ...]."""
    out, run = [], []
    for l in sorted(lines, key=lambda l: (l['t'], l['n'])):
        if l['kind'] == 'advert' and (not run or l['t']-run[-1]['t'] < 60): run.append(l)
        elif l['kind'] == 'advert' or l['kind'] in ('said', 'seen', 'look', 'sign') and run:
            out.append(run); run = [l] if l['kind'] == 'advert' else []
    return out+([run] if run else [])
def paras(lines, notes, known, proper):
    """A stretch of the story, in blocks: {t: when it starts, kind: said | seen | look | sign | note, text, pic: the moment to look at}."""
    out, para = [], []; marked = any(map(starts_turn, lines)); caps = sum(not re.search('[a-z]{2}', l['text']) for l in lines if l['kind'] == 'said') > .5*max(1, sum(l['kind'] == 'said' for l in lines))
    under = False                                                                          # the last words were written on the picture, under somebody speaking another language
    def close():
        nonlocal para, under
        under = False
        if para:
            s = para[0][2]+''.join(('\n' if new else ' ')+x for _, _, x, _, new in para[1:]); s = sentence(s) if caps else s; s = re.sub(r'(?:\(([^()]{2,40})\) *){2,}', lambda m: '('+'; '.join(dict.fromkeys(x.strip() for x in re.findall(r'\(([^()]+)\)', m[0])))+') ', s)
            eye = next(((t, k) for t, k, *_ in para if k in ('seen', 'look')), None); said = [t for t, k, *_ in para if k == 'said']
            out.append({'t': para[0][0], 'kind': eye[1] if eye else 'said', 'text': s.strip(), 'pic': para[0][3] if eye else said[len(said)//2]})
        para = []
    run = []                                                                               # a break is one line, saying who was selling and for how long; `tv break` reads it out
    def over():
        nonlocal run
        if run: n = round((run[-1]['t']-run[0]['t'])/60); B = brands(run); out.append({'t': run[0]['t'], 'kind': 'sign', 'text': 'adverts'+(': '+', '.join(B) if B else '')+(f"; {n} minute{'s'*(n > 1)} of them" if n else ''), 'pic': run[len(run)//2]['t']})
        run = []
    for l in sorted([*lines, *({**n, 'kind': 'note'} for n in notes)], key=lambda l: (l['t'], l['kind'] == 'note')):
        k = l['kind']
        if k == 'advert':
            if not run: close()
            run.append(l); continue
        if k != 'note': over()
        if k == 'note': close(); out.append({'t': l['t'], 'kind': 'note', 'who': l['who'], 'text': l['text'], 'pic': l['t'], 'file': l.get('pic')}); continue
        if k == 'sign': close(); out.append({'t': l['t'], 'kind': 'sign', 'text': l['text'], 'pic': l['t']+1}); continue
        turn = starts_turn(l)
        if k in ('seen', 'look') or para and l['t']-para[0][0] > 25 and (turn or para[-1][2][-1:] in '.!?)♪' or l['t']-para[0][0] > 45): close()      # not in the middle of a sentence, if it can be helped
        x = f"[{spell(l['text'], known)}]" if k == 'seen' else '{'+l['text']+'}' if k == 'look' else aside(lower(l['text'], proper))
        if k == 'said' and l.get('who') and not speaker_label(l['text']) and (turn or not para or para[-1][1] != 'said'): x = '{'+l['who']+':} '+x
        if k == 'said' and '♪' in x and re.sub(r'\W', '', x):                          # a song goes along as one: ♪ line / line / line ♪
            x = re.sub(r'\s*♪\s*', ' ', x).strip()
            if para and para[-1][2].endswith(' ♪'): para[-1] = (*para[-1][:2], para[-1][2][:-2]+' / '+x+' ♪', *para[-1][3:]); continue
            x = f'♪ {x} ♪'
        if k == 'said' and l.get('written'): x, turn, under = x if under else '(written underneath:) '+x, not under, True
        elif k == 'said': turn, under = turn or under, False
        para.append((l['t'], k, x, happens(l), bool(turn or para and para[-1][1] in ('seen', 'look') and k == 'said' and marked)))
    close(); over(); return sorted(out, key=lambda b: b['t'])
def short(x, most):
    """The front of a sentence, up to a place where somebody might have stopped."""
    if len(x) <= most: return x
    cut = max((m.start() for m in re.finditer(r'[.;](?= )|,? (?:then|while|as|and then) |, (?=(?:with|who)\b|\w+ing\b)', x[:most]) if m.start() > 40), default=0) or x.rfind(' ', 0, most)
    return re.sub(r'(?:[ ,;.]+(?:and|then|while|as|the|an?|of|to|toward|towards|with|in|on|at|his|her|its))*[ ,;.]*$', '', x[:cut])+'.'
def minute(lines, since, t, known, proper):
    """For a room with the set on low: what's happened since a moment, short enough to say in a breath or two. Up to three things seen (four, if
    they're short), and what was last said or sung, in the order they went. The newest thing seen used to go by itself: it was as often as not a man on a horse, nobody ever spoke, and when he burned the
    cabin down it wasn't told. When there are more than three it's the ones with the most in them that hadn't been on the screen before. Returns the parts, 560 letters or
    so in all, and the numbers of the ones to have a picture of."""
    pics = [l for l in lines if l['kind'] in ('seen', 'look', 'advert') and not l.get('said')]; now = []
    for l in sorted((l for l in lines if max(since, t-75) < l['t'] <= t), key=lambda l: (l['t'], l['n'])):
        if l['kind'] == 'sign': now = []                                                    # another programme: what went before isn't this one's
        else: now.append(l)
    def sold(l):                                                                            # said in an advert, so not said in the show
        a, b = [p for p in pics if p['t'] <= l['t']+1][-1:], [p for p in pics if p['t'] > l['t']+1][:1]
        return bool(a) and a[0]['kind'] == 'advert' and (not b or b[0]['kind'] == 'advert' or b[0]['t']-l['t'] > 20)
    T, last = [], -999
    for l in now:
        if l['kind'] == 'advert': last = -999
        if l['kind'] != 'said' or sold(l): continue
        sung = '♪' in l['text']; x = re.sub(r'\s+', ' ', re.sub(r'\([^)]*\)|\[[^\]]*\]', ' ', lower(l['text'], proper))).strip(' -—>♪')
        if not re.search(r'\w', x): continue
        if T and T[-1]['sung'] == sung and l['t']-last < (12 if sung else 5) and (sung or not starts_turn(l)): T[-1]['x'] += (' / ' if sung else ' ')+x
        else: T.append({'t': l['t'], 'x': x, 'n': l['n'], 'sung': sung})
        last = l['t']
    room = 200; Q = []
    for q in reversed(T):
        if Q and (len(q['x']) > room or len(Q) > 3): break
        Q.insert(0, q); room -= len(q['x'])
    seen = {}
    for l in pics:
        if t-600 < l['t'] <= since and l['kind'] != 'advert':
            for w in set(W(l['text'])): seen[w] = seen.get(w, 0)+1
    E = [l for l in now if l['kind'] in ('seen', 'look') and len(W(l['text'])) > 3]; share = min(220, (560-min(240, sum(len(q['x']) for q in Q)))//max(1, min(3, len(E))))
    E = [{**l, 'x': short(spell(l['text'], known) if l['kind'] == 'seen' else l['text'], share)} for l in E]; keep = []
    while E and (len(keep) < 3 or len(keep) == 3 and sum(len(p['x']) for p in [*Q, *keep, *E]) <= 600):
        best = max(E, key=lambda l: (sum(len(w) > 3 and not seen.get(w) for w in set(W(l['x']))), l['t'])); E.remove(best); keep.append(best)
        for w in W(best['x']): seen[w] = seen.get(w, 0)+1
    out = []
    for at, k, x in sorted([(l['t'], l['kind'], l['x']) for l in keep]+[(q['t'], 'said', f"♪ {q['x']} ♪" if q['sung'] else sentence(q['x'])) for q in Q], key=lambda p: p[0]):
        if k == 'said' and out and out[-1]['kind'] == 'said': out[-1]['words'] += '\n'+x
        else: out.append({'kind': k, 'words': x})
    return (out, sorted(l['n'] for l in keep) or [q['n'] for q in Q[-1:]]) if out else sponsor(lines, now, since, proper)
def sponsor(lines, now, since, proper):
    """One advert out of each break, for a room with the set on low. They're worth having: nothing goes out of date faster.
    It's the one with the most in it that hasn't been on yet, and a line of what it said, if there's one that's surely its own."""
    A = [l for l in now if l['kind'] == 'advert' and not l.get('said') and len(W(l['text'])) > 6]
    show = max((l['t'] for l in lines if l['kind'] in ('seen', 'look') and l['t'] <= since+1), default=-1)      # the last anybody saw of the programme. (A stray word of talk doesn't end a break.)
    began = min((l['t'] for l in lines if l['kind'] == 'advert' and l['t'] > show), default=0)
    if not A or since-began >= 45: return [], []                                            # this break has had its one
    old = {w for l in lines if l['kind'] == 'advert' and not l.get('said') and l['t'] <= since for w in W(l['text'])}
    new = lambda l: len({w for w in W(short(l['text'], 220)) if len(w) > 3}-old); a = max(A, key=new)
    if new(a) < 5: return [], []                                                            # we've seen that one
    x = short(a['text'], 220); out = [{'kind': 'advert', 'words': x[:1].upper()+x[1:]}]
    # Its own words. Where the set has marked what was somebody selling, only those will do, up to the next picture; where it hasn't, nothing from before the first
    # advert was seen. The show's last line used to be read out under a copper kettle.
    pics = [l['t'] for l in lines if l['kind'] in ('seen', 'look', 'advert') and not l.get('said')]; before = max((t for t in pics if t < a['t']), default=-1); after = min((t for t in pics if t > a['t']), default=a['t']+99)
    marked = any(l.get('said') and l['t'] > show for l in lines if l['t'] <= a['t']+6)
    own = [l for l in now if l.get('said') and max(a['t']-12, before) < l['t'] < min(a['t']+6, after)] if marked else [l for l in now if l['kind'] == 'said' and max(a['t']-12, began) <= l['t'] <= a['t']+1]
    said = ' '.join(lower(l['text'], proper) for l in own if '♪' not in l['text'])
    line = next((q for q in re.findall(r'(?:^|(?<=[.!?] ))[A-Z][^.!?♪]*[.!?]', said) if 5 <= len(W(q)) <= 22), None)
    return out+([{'kind': 'said', 'words': line}] if line else []), [a['n']]
def tell(lines, notes, known, proper):
    """The same, to read: what's seen in [brackets], our own guess at a picture in {braces}, what's said as it was said, and the sofa's remarks where they belong."""
    return '\n'.join(f"            {p['who']}, at {mm(p['t'])}: {p['text']}"+(f"  [{p['file']}]" if p.get('file') else '') if p['kind'] == 'note' else f"{mm(p['t']):>6}  -- {p['text']} --" if p['kind'] == 'sign' else f"{mm(p['t']):>6}  "+p['text'].replace('\n', '\n        ') for p in paras(lines, notes, known, proper))
