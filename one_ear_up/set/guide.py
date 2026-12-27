#!/usr/bin/env python3
"""What's on. The stations send their own guide down the aerial, about twelve hours of it; this collects it, a few seconds from each, one tuner at a time.
usage: tv-guide [CHANNEL ...]      no channel: every station that comes in. Writes guide.json: {"12.1": {"name", "shows": [[start, minutes, title], ...]}}"""
import json, os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from files import save
from settings import BOX, HOME, LATE, LEAVE
class NoBox(OSError): pass
def box(p):
    try: return json.load(urllib.request.urlopen(f'http://{BOX}/{p}', timeout=5))
    except (OSError, ValueError) as e: raise NoBox(f"there's no HDHomeRun answering at {BOX}. Its address goes in settings.json, as \"box\". ({e})") from None
def busy(): return sum('TargetIP' in t or 'Frequency' in t for t in box('status.json'))
def spare():
    """How many tuners there are for us, once the ones the rest of the house always keeps are left alone."""
    return box('discover.json').get('TunerCount', 2)-LEAVE-busy()
def sections(ts):
    """Whole tables out of a broadcast: (packet id, bytes)."""
    part = {}; i = ts.find(b'\x47')
    while 0 <= i and i+188 <= len(ts):
        p = ts[i:i+188]
        if p[0] != 0x47: i = ts.find(b'\x47', i+1); continue
        i += 188; pid = (p[1] & 31) << 8 | p[2]
        if not p[3] & 16 or pid < 0x100: continue
        q = p[4+(1+p[4] if p[3] & 32 else 0):]
        if p[1] & 64:
            if not q: continue
            if pid in part: yield pid, bytes(part[pid]+q[1:1+q[0]])
            part[pid] = bytearray(q[1+q[0]:])
        elif pid in part: part[pid] += q
def tables(s):
    while len(s) > 3 and s[0] != 0xFF:
        n = 3+((s[1] & 15) << 8 | s[2])
        if n > len(s): return
        yield s[:n]; s = s[n:]
def text(x):
    """A title: only the plain kind (uncompressed Latin or UTF-16); a compressed one is left out, not guessed."""
    if len(x) < 8: return ''
    comp, mode, n = x[5], x[6], x[7]; b = x[8:8+n]
    return '' if comp else (b.decode('utf-16-be', 'replace') if mode == 0x3F else b.decode('latin1')).strip()
def read(ts):
    chan, eit, shows = {}, set(), {}; S = list(sections(ts))
    for pid, s in S:
        if pid != 0x1FFB: continue
        for t in tables(s):
            if t[0] in (0xC8, 0xC9):
                k = 10
                for _ in range(t[9]):
                    if k+32 > len(t): break
                    chan[t[k+28] << 8 | t[k+29]] = (f"{(t[k+14] & 15) << 6 | t[k+15] >> 2}.{(t[k+15] & 3) << 8 | t[k+16]}", t[k:k+14].decode('utf-16-be', 'replace').strip('\0 ')); k += 32+((t[k+30] & 3) << 8 | t[k+31])
            if t[0] == 0xC7:
                k = 11
                for _ in range(t[9] << 8 | t[10]):
                    if k+11 > len(t): break
                    if 0x100 <= (t[k] << 8 | t[k+1]) <= 0x17F: eit.add((t[k+2] & 31) << 8 | t[k+3])
                    k += 11+((t[k+9] & 15) << 8 | t[k+10])
    for pid, s in S:
        if pid not in eit: continue
        for t in tables(s):
            if t[0] != 0xCB or (t[3] << 8 | t[4]) not in chan: continue
            k = 10
            for _ in range(t[9]):
                if k+10 > len(t): break
                at = 315964800+int.from_bytes(t[k+2:k+6], 'big')-18; mins = ((t[k+6] & 15) << 16 | t[k+7] << 8 | t[k+8])/60; n = t[k+9]
                if (ti := text(t[k+10:k+10+n])): shows.setdefault(chan[t[3] << 8 | t[4]][0], {})[round(at/60)*60] = [round(at/60)*60, round(mins), ti]
                k += 10+n
                if k+2 > len(t): break
                k += 2+((t[k] & 15) << 8 | t[k+1])
    return {c: {'name': n, 'shows': sorted([t+60*LATE.get(c, 0), m, ti] for t, m, ti in shows.get(c, {}).values())} for c, n in chan.values()}
def sip(mhz, secs=9):
    b = bytearray(); r = urllib.request.urlopen(f'http://{BOX}:5004/auto/ch{mhz}?duration={secs}', timeout=9)
    while (x := r.read(65536)): b += x
    return bytes(b)
def merge(new):
    p = HOME+'/guide.json'; old = {}
    try: old = json.load(open(p))
    except Exception: pass
    for c, g in new.items():
        keep = {s[0]: s for s in old.get(c, {}).get('shows', []) if s[0]+s[1]*60 > time.time()-7200}; keep.update({s[0]: s for s in g['shows']}); old[c] = {'name': g['name'], 'shows': sorted(keep.values()), 'read': round(time.time())}
    save(p, old); return old
def places():
    """Every frequency the box has a station on, from its own list. (ATSC 1 only: the new format sends its guide another way.)"""
    return sorted({x['Frequency']//1000000 for x in box('lineup.json?tuning') if x.get('Frequency') and x.get('Modulation') == '8vsb'})
def fetch(freqs, say=lambda f, i, new: None):
    for i, f in enumerate(freqs):
        new = {}
        for _ in range(30):
            if spare() > 0: break
            time.sleep(4)
        else: say(f, i, None); break                                                     # they're all wanted, and two minutes is long enough to stand about
        try: new = read(sip(f*1000000)); merge(new)
        except (TimeoutError, urllib.error.URLError): pass                             # nothing there today
        except Exception as e: print(f, 'MHz: not read', e, file=sys.stderr)
        say(f, i, new)
if __name__ == '__main__':
    want = sys.argv[1:]
    if any(w.startswith('-') for w in want): print(__doc__); sys.exit()
    os.makedirs(HOME, exist_ok=True)
    try: known = json.load(open(HOME+'/where.json'))
    except Exception: known = {}
    def say(f, i, new):
        if sys.stderr.isatty(): print(f"{i+1} of {len(F)}: {'every tuner was busy' if new is None else ', '.join(f'{c} {g['name']}' for c, g in new.items()) or 'nothing coming in'}", file=sys.stderr, flush=True)
        got.update(new or {}); full.append(new is None)
    got = {}; full = []
    try:
        F = sorted({known[c] for c in want if c in known}) if want and all(c in known for c in want) else places()
        if not F: raise SystemExit(f'The box has no American (ATSC 1) stations on its list. If it\'s new, it wants to scan for channels first: http://{BOX}')
        fetch(F, say)
        print(f"{len(got)} station{'' if len(got) == 1 else 's'} came in, {sum(bool(g['shows']) for g in got.values())} with listings. `tv guide` has what's on." if got else 'Nothing read: every tuner was busy. Try again when somebody\'s finished.' if any(full) else 'No station came in. Is the aerial plugged in?')
    except NoBox as e: raise SystemExit(str(e)[0].upper()+str(e)[1:])
