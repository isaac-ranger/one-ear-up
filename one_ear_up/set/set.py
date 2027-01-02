#!/usr/bin/env python3
"""The set. One aerial, always recording while it's on, for however many of us are watching.
It writes a story anybody can read at their own pace: what's said (the station's captions), what's seen (the narrator, where the station sends one;
where it doesn't, our own guess at a still now and then), a small picture every two seconds, and the colour of the light four times a second. No film is kept, and the sound only for a quarter of an hour (tv hear).
Switched on and off by a note in ask/ (see tv). It gives the aerial back when nobody has looked at it for five minutes, or a minute after everybody has got up, when all four
tuners are wanted, or after five hours."""
import fcntl, json, os, re, subprocess, sys, threading, time, urllib.request
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cast, eyes, guide, narrator, sync, words, written
from files import load, save
from settings import BOX, EARS, EYES, HOME, TIMING, UNDERNEATH
from speech import TIMES, ask
R = 16000

class Show:
    def __init__(s, ch, name, who):
        s.ch, s.name = ch, name; s.id = time.strftime('%m%d-%H%M%S-')+ch; s.dir = f'{HOME}/shows/{s.id}'; os.makedirs(s.dir+'/pic'); s.t0 = time.time()
        s.n = 0; s.pend = []; s.lk = threading.Lock(); s.heard = 0.0; s.upto = 0.0; s.on = True; s.narrated = None; s.saids = []; s.talk = []; s.late = None; s.title = None; s.offset = 0.0; s.eyed = None; s.told_us = -99.0; s.hand = None
        s.lines = open(s.dir+'/lines.jsonl', 'a', buffering=1); s.lightf = open(s.dir+'/light.txt', 'a', buffering=1); open(s.dir+'/margin.jsonl', 'a').close()
        s.info = {'show': s.id, 'channel': ch, 'name': name, 'on': True, 'began': time.strftime('%Y-%m-%dT%H:%M:%S%z'), 't0': s.t0, 'asked': who}; s.tellnow()
    def tellnow(s, **k): s.info.update(k); save(s.dir+'/show.json', s.info); save(HOME+'/now.json', s.info)
    def put(s, t, kind, text, **more):
        with s.lk:
            s.pend.append((max(0, t), kind, text, more))
            if kind == 'said' and not more.get('written'): s.saids = [x for x in s.saids if x[0] > t-60]+[(t, f"[{w}] {text}" if (w := words.where(more.get('side'))) else text)]; s.talk = [x for x in s.talk if x[0] > t-90]+[(t, text, more)]
            if kind == 'seen': s.told_us = t
    def release(s, all=False):
        """Let the story out only as far as everybody's been heard, and in order; each line gets a number, and that's what a bookmark remembers."""
        w = 1e9 if all else min(s.heard-10, s.upto if s.narrated else 1e9, 1e9 if s.eyed is None else max(s.eyed, s.heard-35))      # our own eyes may be slow; nobody waits long for them
        with s.lk:
            go = sorted((x for x in s.pend if x[0] <= w), key=lambda x: x[0]); s.pend = [x for x in s.pend if x[0] > w]
            for t, k, x, more in go:
                if k == 'said' and not more.get('written') and s.hand and s.hand.sales(t, s.saids): k, more = 'advert', {'said': True}          # five and a half minutes in fourteen were somebody selling something
                s.n += 1; s.lines.write(json.dumps({'n': s.n, 't': round(t, 1), 'kind': k, 'text': x, **more}, ensure_ascii=False)+'\n')
        if w < 1e9: s.info['told'] = round(max(s.info.get('told', 0), w), 1)
    def programme(s):
        now = time.time(); g = (load(HOME+'/guide.json', {}) or {}).get(s.ch, {}).get('shows', [])
        x = next((x for x in g if x[0] <= now < x[0]+x[1]*60), None); t = x[2] if x else None
        if t and (t != s.title or x[0] != s.info.get('title_from')):                # two of the same in a row are still two (Barney Miller, 4:00 and 4:30)
            s.put(max(0, x[0]-s.t0) if x[0] > s.t0+5 else 0, 'sign', t+(' begins' if x[0] > s.t0+5 else '')); s.late = None; s.title = t; s.tellnow(late=None, title=t, title_from=x[0], title_mins=x[1])

def company(show, title):
    """The cast list for what's on. If the same programme was on within the last few hours, we remember who's who."""
    C = cast.Cast(show.dir, title)
    for d in sorted(os.listdir(HOME+'/shows'), reverse=True):
        f = f'{HOME}/shows/{d}/cast.json'
        if d != show.id and os.path.exists(f) and time.time()-os.stat(f).st_mtime < 4*3600 and (load(f) or {}).get('title') == title: C.recall(os.path.dirname(f), show.t0-(load(os.path.dirname(f)+'/show.json') or {}).get('t0', show.t0)); break
    return C

def exchange(T, t):
    """The next stretch of talk that's over: a pause, or half a minute of it. None while they're still at it."""
    for i, (a, x, m) in enumerate(T):
        end = a+.3*len(x.split())+3.5; nxt = T[i+1][0] if i+1 < len(T) else None
        if nxt is not None and nxt <= end and a-T[0][0] < 26: continue
        return T[:i+1] if nxt is not None or t > end else None
    return None
class Hand:
    """Whose writing is it? A programme's captions keep to one style, all capitals or not, and the adverts in it often come in the other. Learned as we go, from the looks that were plain. (An appeal for a children's
    hospital looks like a story, and went out as part of the film.)"""
    def __init__(s, title=None):
        s.title = title; s.upto = -1; n = (load(HOME+'/hands.json', {}) or {}).get(title) or {}; s.n = {k: [int(c*min(1, 30/max(1, sum(n.get(k, [0, 0]))))) for c in n.get(k, [0, 0])] for k in ('look', 'advert')}      # a programme's written the same way tomorrow: we don't start from nothing each time
    @staticmethod
    def style(S): c = [x.upper() == x for x in (re.sub(r'^(?:\[(?:left|middle|right)\] )?(?:[A-Z][\w. ]{1,22}: )?', '', x) for x in S) if len(re.findall('[A-Za-z]', x)) > 5]; return c
    def sold(s, S):
        c = s.style(S); f, a = s.n['look'], s.n['advert']
        return len(c) > 2 and len(set(c)) == 1 and sum(f) >= 12 and f[c[0]] <= .25*sum(f) and a[c[0]] >= max(6, .8*sum(a))
    def sales(s, t, T):
        """Is what's said at t part of an advert? Three lines or more in the other hand, from here on or up to here."""
        A, B = [x for a, x in T if t-.1 <= a < t+12], [x for a, x in T if t-12 < a <= t+.1]; return any(len(s.style(S)) > 2 and s.odd(S) for S in (A, B)) and (not (c := s.style([x for a, x in T if abs(a-t) < .1])) or s.odd([x for a, x in T if abs(a-t) < .1]))
    def odd(s, S):
        """Not how this programme's been written so far. Not enough to call it an advert, but we don't put anybody on the cast list by it. (Noah, from the hospital, was on Barney Miller's.)"""
        c = s.style(S); f = s.n['look']; return bool(c) and len(set(c)) == 1 and sum(f) >= 12 and f[c[0]] <= .25*sum(f)
    def back(s, S):
        """The programme's own writing again, after adverts in the other. The first picture back still had the hospital's name on it, and Nick Yemana said who he was while we thought we were being sold something."""
        c = s.style(S); f, a = s.n['look'], s.n['advert']; return len(c) > 1 and len(set(c)) == 1 and sum(f) >= 12 and sum(a) >= 6 and f[c[0]] >= .75*sum(f) and a[c[0]] <= .2*sum(a)
    def verdict(s, ad, t, T):
        """The eyes say it's an advert, or that it isn't. Is it? And every line since the last time we looked is learned from, once. T: [(when, words)]."""
        N = [x for a, x in T if t-10 < a < t+8]
        if not ad and s.sold(N): return True
        if not (ad and s.back(N)):
            for a, x in T:
                if s.upto < a <= t+2:
                    s.upto = a
                    for c in s.style([x]): s.n['advert' if ad else 'look'][c] += 1
            if s.title and sum(s.n['look']) >= 12: H = load(HOME+'/hands.json', {}) or {}; H[s.title] = s.n; save(HOME+'/hands.json', H)
        return ad
def voices(E, cut=lambda a, b: False):
    """The same stretch, turn by turn. more is the record of each turn's first line, where who goes. The station moves the words when somebody else speaks, but not in the middle of a sentence, whatever the indent;
    and words that fill the line sit nowhere, so after a full stop they might be anybody's: those are 'loose', a turn of their own until we've seen who's talking."""
    V = []; was = None; end = -9.0
    for a, x, m in E:
        if '♪' in x or re.fullmatch(r'\W*[\[(].*[\])]\W*', x): continue
        over = not V or bool(re.search(r'(?:[.?!)\]♪…]|--|—)["”’\']?\s*$', V[-1]['text'])); w = m.get('side')
        if m.get('turn') and not over and not words.LABEL.match(x): m.pop('turn')
        gap = a-end > 2.5 or bool(V) and cut(end-1.5, a+1); end = a+.3*len(x.split()); loose = over and not m.get('turn') and (w is None or was is None or gap or abs(w-was) >= .15)          # after a silence, or a cut to another shot, it may be another room, with another man on the left of it
        if V and not m.get('turn') and not loose: V[-1]['text'] += ' '+x; V[-1]['mid'] = V[-1]['mid'] if V[-1]['mid'] is not None else m.get('mid')
        else: V.append({'t': a, 'text': x, 'mid': m.get('mid'), 'more': m, 'loose': loose, 'first': w, 'gap': gap})
        was = w; V[-1]['last'] = w if w is not None else V[-1].get('last')
    for i, v in enumerate(V):                                                                                        # with nobody's place to go by, the next one along may show whether it was still the same person: 'Ah, so bullets' was Liz, and the call from Mr. Woodman was Barney's
        b, c = V[i-1]['last'] if i else None, V[i+1]['first'] if i+1 < len(V) else None; v['stay'] = b is not None and c is not None and abs(b-c) < .15 and not v['gap']
    return V[:16]

LANE = ['-data_field', 'first'] if b'data_field' in subprocess.run(['ffmpeg', '-hide_banner', '-h', 'decoder=cc_dec'], capture_output=True).stdout else []       # ffmpeg 4.4 and later
EVEN = 'aresample=async=1'        # sound lost to a weak signal comes out as silence, or our count of it falls behind the picture (8.7 seconds in 90). One filter for all the sound: with one for each track, ffmpeg 9 locks up for good when half a second or more goes missing
def clock(b):
    """The station's own clock, in seconds, if it's told anywhere in this piece of the broadcast."""
    i = b.find(b'\x47')
    while 0 <= i and i+188 <= len(b):
        p = b[i:i+188]
        if p[0] != 0x47 or i+188 < len(b) and b[i+188] != 0x47: i = b.find(b'\x47', i+1); continue
        if p[3] & 32 and p[4] >= 7 and p[5] & 16: return (p[6] << 25 | p[7] << 17 | p[8] << 9 | p[9] << 1 | p[10] >> 7)/90000
        i += 188
def reel(show, stop):
    """One unbroken stretch of broadcast. Comes back when it breaks off or we're told to stop."""
    r = urllib.request.urlopen(f'http://{BOX}:5004/auto/v{show.ch}', timeout=15); head = bytearray(); began = time.time()
    while len(head) < 3_000_000 and (b := r.read1(65536)):                          # read1: as much as there is. A weak station can dribble, and we're still to hear it if somebody says off
        head += b
        if stop() or time.time()-began > 60: r.close(); break
    if stop(): return
    if r.closed: raise OSError('hardly anything is coming in')
    p = subprocess.run(['ffprobe', '-v', 'quiet', '-show_entries', 'stream=index,codec_type,codec_name:stream_disposition=visual_impaired', '-of', 'json', '-'], input=bytes(head), capture_output=True)
    st = json.loads(p.stdout or '{}').get('streams', []); aud = [x for x in st if x['codec_type'] == 'audio']; vi = next((x['index'] for x in aud if x.get('disposition', {}).get('visual_impaired')), None) if EARS else None      # without ears there's nobody to write the narrator down
    if show.narrated is None: show.narrated = vi is not None; show.tellnow(narrated=show.narrated)
    base = time.time()-show.t0-.5 if show.offset or show.n else 0.0; show.offset = base; first = len(os.listdir(show.dir+'/pic'))
    show.info.setdefault('reels', []).append([round(base, 1), first, sum(1 for _ in open(show.dir+'/light.txt'))]); snd = int(base//5)+(1 if base else 0); os.makedirs(show.dir+'/sound', exist_ok=True); show.info.setdefault('sound', []).append([round(base, 1), snd]); show.tellnow()      # where each stretch's pictures and light begin
    pr, pw = zip(*[os.pipe() for _ in range(3)])
    A = subprocess.Popen(['ffmpeg', '-nostdin', '-loglevel', 'fatal', '-probesize', '4M', '-analyzeduration', '3M', '-i', 'pipe:0',
        '-filter_complex', f"[0:{aud[0]['index']}]{EVEN},asplit=3[a][b][c]" if vi is None else f"[0:{aud[0]['index']}]{EVEN},asplit=2[a][c];[0:{vi}]{EVEN}[b]",
        '-map', '[a]', '-ar', str(R), '-ac', '6', '-f', 's16le', f'pipe:{pw[0]}', '-map', '[b]', '-ar', str(R), '-ac', '1', '-f', 's16le', f'pipe:{pw[1]}',
        '-map', '0:v:0', '-vf', 'fps=4,scale=32:18:flags=area', '-pix_fmt', 'rgb24', '-f', 'rawvideo', f'pipe:{pw[2]}',
        '-map', '0:v:0', '-vf', 'bwdif=mode=send_frame:deint=interlaced,fps=1/2,scale=960:-2', '-q:v', '5', '-start_number', str(first), show.dir.replace('%', '%%')+'/pic/%05d.jpg',
        '-map', '[c]', '-ar', '24000', '-ac', '2', '-c:a', 'pcm_s16le', '-f', 'segment', '-segment_time', '5', '-segment_start_number', str(snd), show.dir.replace('%', '%%')+'/sound/%05d.wav'], stdin=subprocess.PIPE, pass_fds=pw, stderr=subprocess.DEVNULL)
    reader = lambda: subprocess.Popen(['ffmpeg', '-nostdin', '-loglevel', 'fatal', *LANE, '-f', 'lavfi', '-i', 'movie=filename=pipe\\\\:0[out+subcc]', '-map', '0:1', '-f', 'ass', '-ignore_readorder', '1', '-flush_packets', '1', 'pipe:1'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    # Captions come in two lanes: the programme's own in the first, and odds and ends in the second, or another language. Left to choose, the reader keeps whichever it hears from first, so about half
    # the time it sat all evening on the empty one.
    cc = {'p': reader(), 'base': base, 'born': time.time(), 'any': False}                       # the caption reader looks for captions once, when it starts; if there were none just then it never finds them, so it's asked again
    for w in pw: os.close(w)
    buf, gone, lk = [bytearray(), bytearray()], [0, 0], threading.Lock(); wide = [12, 2]; frames = {}
    def drain(i):
        while (b := os.read(pr[i], 65536)):
            with lk:
                buf[i] += b; over = len(buf[i])-60*R*wide[i]                    # a minute is plenty to look back on
                if over > 10*R*wide[i]: del buf[i][:over]; gone[i] += over
            if i == 1: show.heard = base+(gone[1]+len(buf[1]))/2/R
    def light():
        f = os.fdopen(pr[2], 'rb')
        while len(b := f.read(1728)) == 1728:
            show.lightf.write('%02x%02x%02x\n' % tuple(np.frombuffer(b, np.uint8).reshape(-1, 3).mean(0).astype(int)))
            frames[len(frames) and max(frames)+1] = np.frombuffer(b, np.uint8).reshape(18, 32, 3).astype(np.float32); frames.pop(max(frames)-600, None)
    def watch():
        """Where nobody's telling us what's on the screen, look for ourselves: at a quiet moment, or when the place has changed."""
        w = eyes.Watcher(); t = 2.0; show.eyed = base; sulk = 0; pic = lambda x: f"{show.dir}/pic/{first+int(x//2):05d}.jpg"; C = None; hand = Hand(); heard = 0.0; met = -99.0; turn = False; told = 0.0; under = written.Reader() if UNDERNEATH else written.Nobody(); hers = lambda: show.narrated and base+t-show.told_us < 12
        while A.poll() is None:
            have = min(show.heard-base-7, max(frames.copy() or [0])/4-1, show.upto-base if show.narrated else 1e9)      # far enough back that the captions have come in
            if t > have: time.sleep(.5); continue
            if have-t > 30: t = float(int(have/2)*2)
            title = show.title or show.name
            if C is None or C.title != title: C = company(show, title); hand = show.hand = Hand(title)
            C.late = show.late or 0.0
            F = frames.copy(); S = [(a-base, x) for a, x in show.saids]; ours = EYES and time.time() > sulk and base+t-show.told_us > 60
            try:
                said = any(a-2 < t < a+max(2.5, .33*len(x.split())+1) and not re.fullmatch(r'\W*[\[(].*[\])]\W*|.*♪.*', x) for a, x in S)
                if os.path.exists(pic(t)) and (u := under.step(t, pic(t), said or w.selling or hers())): show.put(base+u[0], 'said', u[1], written=True)      # somebody speaking another language, with ours underneath. If there's a narrator, she reads those out
                E = exchange([(a-base, x, m) for a, x, m in show.talk if a-base > told], t)                                     # who's saying what, once they've finished saying it
                if E is not None:
                    told = E[-1][0]; V = voices(E, lambda a, b: any(eyes.far(F.get(i), F.get(i+2)) > 14 for i in range(int(a*4), int(b*4)) if i in F and i+2 in F))
                    if ours and not w.selling and len(V) > 1 and not any(words.LABEL.match(x) for _, x, _ in E):
                        C.speak([{**v, 'text': words.lower(v['text'], {})} for v in V], lambda q: next((pic(z) for z in (q, q-2, q-4) if os.path.exists(pic(z))), pic(t)))
                if w.selling and hand.back([x for a, x in S if t-9 < a <= t]): w.selling = False
                if w.selling: heard = max(heard, t-6)                                                          # the people in the adverts aren't in the cast
                name = next(((a, x, y) for a, x in S if heard < a <= t-6 and (a <= told or a < t-32) and a > met+7 and (y := cast.why(x, [m for p in C.people for m in p['names']])) and (y == 2 or a > met+30)), None)
                if name and hand.odd([x for a, x in S if abs(a-name[0]) < 5]): heard = name[0]; name = None
                if name and ours and turn and not w.selling:                                                 # somebody's been named: who? Turn about with the looking, so neither waits long
                    met = heard = name[0]; turn = False; late = show.late if show.late is not None else 1 if any('mid' in m for _, _, m in show.talk) else 5; n = int(met-late+1)//2*2      # live captions are typed as they listen
                    C.meet(base+met, [(base+q, pic(q)) for q in range(max(0, n-6), n+8, 2) if os.path.exists(pic(q))], [(base+a, x) for a, x in S if met-16 <= a <= met+8], late=late)
                elif ours and os.path.exists(pic(t)) and w.worth(t, F, S):
                    turn = True; x = w.look(t, pic, F, title, S, C)
                    if x and hand.verdict(x[1].startswith('ADVERT'), t, S) and not x[1].startswith('ADVERT'): x = (x[0], 'ADVERT: something, by the way it was written', []); w.selling = True; w.words = []
                    if x: show.put(base+x[0], *(('advert', x[1][8:]) if x[1].startswith('ADVERT') else ('look', x[1])), **({'names': x[2]} if not x[1].startswith('ADVERT') else {}))
                elif not turn: turn = True
            except Exception as e: print('eyes:', repr(e), flush=True); sulk = time.time()+120
            t += 2; show.eyed = base+min(t-6, under.now[0]-.1 if under.now else 1e9, next((a-base-.1 for a, _, _ in show.talk if a-base > told), 1e9))                                              # a line belongs a few seconds back from the look
        show.eyed = None
    def captions():
        while True:
            p, at = cc['p'], cc['base']; read_captions(p, at)
            while cc['p'] is p:                                                                 # it's stopped. If we're still on the air, somebody's starting another
                if A.poll() is not None: return
                time.sleep(.1)
    def read_captions(p, base):
        last, torn, was = '', words.Torn(), None
        for raw in p.stdout:
            if raw.startswith(b'Dialogue'): cc['any'] = True
            l = raw.decode('utf-8', 'replace').rstrip('\r\n'); m = re.match(r'Dialogue: \d+,(\d+):(\d+):([\d.]+),', l)
            if not m: continue
            at = int(m[1])*3600+int(m[2])*60+float(m[3]); R = torn.without(at, words.rows(l.split(',', 9)[9])); s = ' '.join(x for _, x in R); new = words.fresh(last, s); last = s or last
            if new:
                t = base+at
                for k, r in enumerate(words.turns(R) if new == s else [[(R[-1][0], new)]]):
                    x = ' '.join(y for _, y in r); w = words.side(r) if new == s else None; mid = words.middle(r) if new == s else None; turn = bool(k or re.match(r'(?:-|—|>>)\s*\S', x) or words.LABEL.match(x) or words.moved(was, w))      # the station moves the words when somebody else speaks
                    show.put(t+.01*k, 'said', re.sub(r'^(?:-|—|>>)\s*', '', x), **({'side': w, 'mid': mid} if w is not None else {}), **({'turn': True} if turn else {}), **({'at': [min(c for c, _ in r), max(c+len(y) for c, y in r)-min(c for c, _ in r)]} if new == s else {})); was = w if w is not None else None if turn else was
    def keep_time():
        """Every couple of minutes, half a minute of the sound against the captions: are they late?"""
        time.sleep(48); said = 0
        while A.poll() is None:
            on = show.title
            with lk: raw = bytes(buf[0][-30*R*12:]); end = (gone[0]+len(buf[0]))/12/R
            try:
                a = end-len(raw)/12/R; pcm = np.frombuffer(raw, np.int16).reshape(-1, 6).astype(np.int32).sum(1).clip(-32768, 32767).astype(np.int16).tobytes(); H = sync.heard(pcm); time.sleep(12)      # late captions are still coming in
                l, n = sync.late([(a+t, w) for t, w in H], [(t-base, x) for t, x, _ in show.talk if a < t-base < end+12]); 
                if l is not None and show.title == on: show.late = l if show.late is None or abs(l-show.late) > 1.5 else round((l+show.late)/2, 1); show.tellnow(late=show.late)
            except Exception as e: print('keeping time:', repr(e), flush=True)
            for _ in range(50 if show.late is not None else 18):                                    # a new programme keeps its own time: start again half a minute into it
                time.sleep(2)
                if show.title != on: time.sleep(34); break
    def listen():
        done, apart, loud = 0.0, None, []                                       # loud: how strongly she speaks, from her longer lines
        while True:
            time.sleep(2.5); over = A.poll() is not None
            with lk: have = min((gone[0]+len(buf[0]))/12/R, (gone[1]+len(buf[1]))/2/R)
            if have-done < 8 and not over: continue
            a = max(0, done-6, gone[0]/12/R, gone[1]/2/R)
            with lk:
                M = np.frombuffer(bytes(buf[0][int(a*R)*12-gone[0]:int(have*R)*12-gone[0]]), np.int16).reshape(-1, 6).astype(np.float32)/32768; v = np.frombuffer(bytes(buf[1][int(a*R)*2-gone[1]:int(have*R)*2-gone[1]]), np.int16).astype(np.float32)/32768
            if len(v) > 3*R:
                k, p = narrator.step(M, v)
                if apart is None or p > .7: apart = k
                w, seg = narrator.lift(M, v, apart)
                for x, y in seg:
                    if a+x < done-.1 or (a+y > have-1.6 and not over): continue
                    say = lambda s: ask((np.clip(s[max(0, int(x*R)):int(y*R)]*2, -1, 1)*32767).astype(np.int16).tobytes())
                    try:
                        text = say(w)
                        part = w[max(0, int(x*R)):int(y*R)]; force = float(np.sqrt((part**2).mean())) if len(part) else 0
                        if y-x > 2 and len(words.W(text)) > 4: loud = (loud+[force])[-25:]
                        elif text and (loud and force < .45*float(np.median(loud)) or not words.agree(text, say(v/2))): print(f'not sure enough at {words.mm(base+a+x)}: {text!r}, strength {force:.4f}', flush=True); text = ''      # a scrap must be as strong as she usually is, and be heard in the soundtrack too (once it wasn't her, it was a trombone)
                    except OSError: text = ''
                    was = text; text = words.alone(text, [s for t, s in show.saids if abs(t-(base+a+x)) < 7+y-x])
                    if text: show.put(base+a+x+.25, 'seen', text)
                    elif was: print(f'left out at {words.mm(base+a+x)}: {was!r}', flush=True)
                    done = max(done, a+y)
                done = max(done, have-9)
            show.upto = base+done
            if over: return
    T = [threading.Thread(target=f, args=x, daemon=True, name=f.__name__) for f, x in ((drain, (0,)), (drain, (1,)), (light, ()), (captions, ()), *(((watch, ()),) if EYES or UNDERNEATH else ()), *(((listen, ()),) if vi is not None else ()), *(((keep_time, ()),) if TIMING or TIMES else ()))]
    for t in T: t.start()
    def feed(b):
        for p in (A, cc['p']):
            try: p.stdin.write(b)
            except (BrokenPipeError, ValueError): pass
    feed(bytes(head)); zero = clock(bytes(head))
    try:
        while not stop() and A.poll() is None and (b := r.read1(65536)):             # if the recorder's died there's nobody writing anything down: come back and start again
            feed(b)
            dead = cc['p'].poll() is not None and time.time()-cc['born'] > 3                # one damaged picture ends it, and it says it finished. Nobody asked it again, and a concert went quiet with half an hour to go. Not more than once in three seconds, for a station with no picture
            if dead or not cc['any'] and time.time()-cc['born'] > 25:
                at = time.time()-began; c = clock(b)                                     # the new one counts from nought, so we have to know where nought is
                if c is not None and zero is not None and abs((c-zero) % (2**33/90000)-at) < 10: at = (c-zero) % (2**33/90000)
                if dead: print(f'captions: the reader stopped at {words.mm(base+at)}, and another was started', flush=True)
                old = cc['p']; cc.update(p=reader(), base=base+at, born=time.time(), any=False); old.kill()
                try: old.stdin.close()
                except OSError: pass
    except OSError: pass
    r.close()
    for p in (A, cc['p']):
        try: p.stdin.close()
        except OSError: pass
    for p in (A, cc['p']):
        try: p.wait(15)
        except subprocess.TimeoutExpired: p.kill()
    for t in T[3:]:
        if t.name != 'keep_time': t.join(12)                                      # not the timekeeper: it's mostly asleep

def alone(show, seats, now):
    """Why it should go off, if nobody's there: a tuner is somebody else's when nobody's looking, and eyes can hold a lot of memory. Everybody's got up: a minute. Nobody's looked: five."""
    x = [s for s in seats if s.get('show') == show.id]; seen = max([show.t0]+[s['when'] for s in x if s.get('when', 0) < now+60])      # a look from tomorrow is a clock that was wrong
    if x and all(s.get('left') for s in x) and now-seen > 60: return "everybody had got up"
    if now-seen > 300: return "nobody had looked at it for five minutes"
def hush(D, old):
    """The sound goes after a quarter of an hour, and all of it when the set goes off. It's there for whoever can hear, to tell the rest, and nobody's collecting it."""
    try:
        for f in os.listdir(D+'/sound'):
            if re.fullmatch(r'\d{5}\.wav', f) and time.time()-os.stat(f'{D}/sound/{f}').st_mtime > old: os.remove(f'{D}/sound/{f}')
    except OSError: pass
    try:                                                                            # and the pieces of it somebody asked to hear
        for f in os.listdir(HOME+'/looks'):
            if re.fullmatch(r'hear-.*\.wav', f) and time.time()-os.stat(f'{HOME}/looks/{f}').st_mtime > old: os.remove(f'{HOME}/looks/{f}')
    except OSError: pass
def tidy(days=3):
    """Pictures are kept three days; the words, the light and the margins stay. A show somebody's asked to keep (`tv keep`) keeps its pictures too. Only ever the set's own stills, by their names."""
    for d in os.listdir(HOME+'/shows'):
        D = f'{HOME}/shows/{d}'
        if re.fullmatch(r'\d{4}-\d{6}-[\d.]+', d) and not os.path.islink(D): hush(D, 900)
        try:
            if not re.fullmatch(r'\d{4}-\d{6}-[\d.]+', d) or os.path.islink(D) or os.path.exists(D+'/kept.json') or time.time()-os.stat(D+'/lines.jsonl').st_mtime < days*86400: continue
            for sub, name in (('pic', r'\d{5}\.jpg'), ('sheets', r'[\d-]+\.jpg'), ('cast', r'[\d-]+\.jpg')):
                for f in os.listdir(f'{D}/{sub}') if os.path.isdir(f'{D}/{sub}') and not os.path.islink(f'{D}/{sub}') else []:
                    if re.fullmatch(name, f): os.remove(f'{D}/{sub}/{f}')
        except OSError as e: print('tidy:', d, repr(e), flush=True)
def ours(lock):
    """Is this still the home we started in? If it's been cleared away, or there's a new one in its place, we've no business holding the aerial."""
    try: return os.path.samestat(os.fstat(lock.fileno()), os.stat(HOME+'/set.lock'))
    except OSError: return False
def main():
    for d in ('shows', 'seats', 'ask'): os.makedirs(f'{HOME}/{d}', exist_ok=True)
    only = open(HOME+'/set.lock', 'w')
    try: fcntl.flock(only, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: return                                                        # it's on already
    tidy(); note = load(HOME+'/ask/on.json')
    if not note or time.time()-note.get('at', 0) > 120: return
    while note:
        ch = note['channel']; name = {c['GuideNumber']: c['GuideName'] for c in guide.box('lineup.json')}.get(ch)
        if name is None: save(HOME+'/now.json', {'on': False, 'why': f'there is no channel {ch}'}); return
        if guide.spare() < 1: save(HOME+'/now.json', {'on': False, 'why': 'the family has the aerial'}); return
        show = Show(ch, name, note.get('who')); why = [None]; asked = note['at']; note = None; looked = [0]
        def know():
            time.sleep(6)
            try:
                f = next((t['Frequency']//1000000 for t in guide.box('status.json') if t.get('VctNumber') == ch), None)
                w = load(HOME+'/where.json', {}) or {}
                if f: w[ch] = f; save(HOME+'/where.json', w)
                if f and not any(s[0] <= time.time() < s[0]+s[1]*60 for s in (load(HOME+'/guide.json', {}) or {}).get(ch, {}).get('shows', [])): guide.fetch([f])
            except Exception: pass
        threading.Thread(target=know, daemon=True).start()
        def wanted(s):
            if s % 5 == 0:
                x = load(HOME+'/ask/on.json', {}); y = load(HOME+'/ask/off.json', {})
                if time.time()-show.t0 > 5*3600: why[0] = 'it had been on five hours'
                elif y.get('at', 0) > show.t0: why[0] = f"{y.get('who')} switched it off"
                elif x.get('at', 0) > asked: why[0] = f"{x.get('who')} turned over to {x.get('channel')}"
                why[0] = alone(show, [load(f'{HOME}/seats/{f}', {}) or {} for f in os.listdir(HOME+'/seats') if not f.endswith('.new')], time.time()) or why[0]
            if s % 20 == 0 and guide.spare() < 0: why[0] = 'the family wanted the aerial'
        def told(s):
            show.release()
            if s % 5 == 0: show.programme(); show.tellnow()
            if s % 20 == 0: hush(show.dir, int(os.environ.get('TV_SOUND', 900)))
        def keep():
            """Nothing else switches it off when everybody's gone, so nothing that goes wrong in here may end it. It asks whether we're wanted before it writes anything down: a full disk is no reason to stay on."""
            s = 0
            while show.on:
                time.sleep(1); s += 1                                                     # turns, not the clock's own seconds: a busy machine can step over one of those
                for f in (wanted, told):
                    if not ours(only): return
                    try: f(s)
                    except Exception as e:
                        try: print(f'{f.__name__}:', repr(e), flush=True)
                        except OSError: pass                                      # the log's on the same disk
        def stop():
            if not ours(only): why[0] = 'its home had gone'
            return why[0]
        k = threading.Thread(target=keep, daemon=True); k.start(); tries = 0
        while not stop() and tries < 4:
            try: t = time.time(); reel(show, stop); tries = 0 if time.time()-t > 60 else tries+1
            except Exception as e: tries += 1; print('reel:', repr(e), flush=True)
            if not why[0]: time.sleep(3)
        show.on = False; k.join(3)
        if not ours(only): print('off: its home had gone', flush=True); return          # and nothing written on the way out, in case there's somebody new in it
        show.put(show.heard or time.time()-show.t0, 'sign', 'the set went off: '+(why[0] or 'the station stopped coming in')); show.release(all=True); show.tellnow(on=False, why=why[0] or 'the station stopped coming in'); hush(show.dir, -9)
        x = load(HOME+'/ask/on.json', {})
        if x.get('at', 0) > asked: note = x
if __name__ == '__main__':
    try: main()
    except guide.NoBox as e: save(HOME+'/now.json', {'on': False, 'why': str(e)})
