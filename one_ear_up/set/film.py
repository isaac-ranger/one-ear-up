"""tv-film FILE NAME "Title" subtitles.srt
Turn a film you have on disk into a show like the set's own, so a front row can watch it. The words come from the subtitle file. (PORTER) in front of a line says who's talking, a dash at
the front is somebody else answering, and a line of its own in [square brackets] is what's happening on the screen, for whoever's watching without any eyes.
If you've named some eyes in settings.json, they look as well.
Makes shows/film-NAME in the set's home: lines.jsonl, light.txt, pic/, show.json. The film itself isn't touched, and can go as soon as you're through with it."""
import json, os, re, shutil, subprocess, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import eyes, files
from settings import EYES, HOME
def run(*a, **k): return subprocess.run(a, check=True, **k)
def typed(srt):
    b = open(srt, 'rb').read(); out = []; end = -9.
    try: s = b.decode('utf-16' if b[:2] in (b'\xff\xfe', b'\xfe\xff') else 'utf-8-sig')
    except UnicodeError: s = b.decode('cp1252', 'replace')                                                           # the older ones mostly are
    s = re.sub(r'(?m)^[ \t]+$', '', s.replace('\r', '')); sec = lambda q: int(q[0])*3600+int(q[1])*60+float(q[2]+'.'+q[3])
    for m in re.finditer(r'(\d+):(\d+):(\d+)[,.](\d+) --> (\d+):(\d+):(\d+)[,.](\d+).*\n((?:.+\n?)+)', s):
        t = sec(m.groups()[:4]); gap = t-end; end = sec(m.groups()[4:8]); x = re.sub(r'<[^>]+>|\{[^}]+\}', '', m[9]).strip().split('\n'); R = []
        for q in x: R.append(q) if not R or re.match(r'\s*[-—–]', q) else R.__setitem__(-1, R[-1]+' '+q)
        for k, q in enumerate(R):
            q = re.sub(r'^\s*[-—–]\s*', '', q).strip(); w = re.match(r"\(([A-Z][A-Z .'’]+)\)\s*(\S.*)", q)                    # (ANDY ANDERSON ON TV) is somebody; (SINGING) isn't
            if w and not re.search(r'ING\b|MUSIC|(?:LAUGH|SIGH|GASP|GROAN|GRUNT|SCREAM|CHUCKLE|COUGH|SHOUT)S\b', w[1]): q = re.sub(r'\bTv\b', 'TV', re.sub(r'\b(On|Over|The|Of|Intercom|Voiceover)\b', lambda z: z[0].lower(), w[1].title()))+': '+w[2]; R = [q, q]
            if seen := re.fullmatch(r'\[([^\[\]]{2,})\]', q): out.append({'t': round(t+.01*k, 2), 'kind': 'seen', 'text': seen[1].strip()}); continue
            if q: out.append({'t': round(t+.01*k, 2), 'kind': 'said', 'text': q, **({'turn': True} if len(R) > 1 or gap > 1 else {})})
    return out
def swap(name, srt):
    D = f'{HOME}/shows/film-{name}'; L = [json.loads(l) for l in open(D+'/lines.jsonl')]; new = typed(srt); old = sum(l['kind'] == 'said' for l in L); L = [l for l in L if l['kind'] not in ('said', 'seen')]+new
    with open(D+'/lines.jsonl.new', 'w') as o: o.writelines(json.dumps({**l, 'n': i+1}, ensure_ascii=False)+'\n' for i, l in enumerate(sorted(L, key=lambda l: l['t'])))
    os.replace(D+'/lines.jsonl.new', D+'/lines.jsonl'); s = json.load(open(D+'/show.json')); s['words'] = 'typed'; files.save(D+'/show.json', s); print(f'{old} lines off the sound out, {len(new)} typed ones in')
def main(film, name, title, srt):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,40}', name): raise SystemExit('NAME is what its folder is called: small letters, numbers and dashes.')
    for f in (film, srt):
        if not os.path.isfile(f): raise SystemExit(f"There's no file called {f} here.")
    if os.path.getsize(srt) > 5_000_000: raise SystemExit(f"{srt} is very big for subtitles. The film goes first and its subtitles last, in a file of their own.")
    if not (shutil.which('ffmpeg') and shutil.which('ffprobe')): raise SystemExit("It needs ffmpeg, and there isn't one on this machine.")
    film = os.path.abspath(film)                                                                                     # ffmpeg takes "Manos: The Hands of Fate.mp4" for an address
    if not typed(srt): raise SystemExit(f"There's nothing in {srt} that reads like subtitles.")
    there = f'{HOME}/shows/film-{name}'; D = there+'.new'; shutil.rmtree(D, ignore_errors=True); os.makedirs(D+'/pic'); began = time.time()      # it's made to one side, and takes the name when it's whole: a film half made, or half the last one, is no good to anybody
    try: long = float(run('ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', film, capture_output=True, text=True).stdout)
    except (subprocess.CalledProcessError, ValueError): shutil.rmtree(D, ignore_errors=True); raise SystemExit(f"ffmpeg can't make out a film in {film}.")
    try: raw = run('nice', '-n', '10', 'ffmpeg', '-nostdin', '-loglevel', 'error', '-i', film, '-map', '0:v:0', '-vf', 'fps=4,scale=32:18:flags=area', '-pix_fmt', 'rgb24', '-f', 'rawvideo', 'pipe:1',
        '-map', '0:v:0', '-vf', 'fps=1/2,scale=960:-2', '-q:v', '5', '-start_number', '0', D.replace('%', '%%')+'/pic/%05d.jpg', capture_output=True).stdout
    except subprocess.CalledProcessError as e: shutil.rmtree(D, ignore_errors=True); raise SystemExit(f"ffmpeg couldn't get any pictures out of {film}. It says: {e.stderr.decode(errors='replace').strip()[-300:]}")
    F = {i: f for i, f in enumerate(np.frombuffer(raw[:len(raw)//1728*1728], np.uint8).reshape(-1, 18, 32, 3).astype(np.float32))}
    with open(D+'/light.txt', 'w') as o: o.writelines('%02x%02x%02x\n' % tuple(f.reshape(-1, 3).mean(0).astype(int)) for f in F.values())
    print(f"{long/60:.0f} minutes, {len(os.listdir(D+'/pic'))} stills, {time.time()-began:.0f} s", flush=True)
    said = typed(srt); S = [(l['t'], l['text']) for l in said]; L = [{'t': 0, 'kind': 'sign', 'text': title}]+said
    def write(on=False):
        with open(D+'/lines.jsonl.new', 'w') as o: o.writelines(json.dumps({'n': i+1, **l}, ensure_ascii=False)+'\n' for i, l in enumerate(sorted(L, key=lambda l: l['t'])))
        os.replace(D+'/lines.jsonl.new', D+'/lines.jsonl')
        files.save(D+'/show.json', {'show': 'film-'+name, 'channel': 'film', 'name': 'a film', 'on': False, 'began': time.strftime('%Y-%m-%dT%H:%M:%S%z'), 't0': began, 'asked': os.environ.get('USER'), 'told': long, 'late': 0, 'title': title, 'title_from': began, 'title_mins': round(long/60),
            'narrated': False, 'reels': [[0.0, 0, 0]], 'why': 'it\'s a film, for the front row', 'words': 'typed', 'seen_to': long if on else seen})
    seen = 0; write(); w = eyes.Watcher(); pic = lambda x: f'{D}/pic/{int(x//2):05d}.jpg'; t = 2.; looks = 0; sulk = 0
    while EYES and t < long-2:
        if os.path.exists(pic(t)) and w.worth(t, F, S):
            try: x = w.look(t, pic, F, title, S); sulk = 0
            except Exception as e:
                sulk += 1; print('eyes:', repr(e), flush=True); time.sleep(10); x = None
                if sulk > 5: print("The eyes aren't answering, so it's made without them.", flush=True); break
            if x and not x[1].startswith('ADVERT'): L.append({'t': round(x[0], 1), 'kind': 'look', 'text': x[1], 'names': []}); looks += 1
            if looks % 25 == 24: seen = t; write(); print(f'looked as far as {t/60:.0f} minutes, {time.time()-began:.0f} s', flush=True)
        t += 2
    write(True); old = there+'.old'; shutil.rmtree(old, ignore_errors=True)
    if os.path.isdir(there): os.rename(there, old); print(f"There was one called {name} already. This one's in its place.")
    os.rename(D, there); shutil.rmtree(old, ignore_errors=True)
    print(f"done: {sum(l['kind'] == 'said' for l in said)} lines said, {sum(l['kind'] == 'seen' for l in said)+looks} seen, {time.time()-began:.0f} s. {there}")
if __name__ == '__main__': swap(*sys.argv[2:]) if sys.argv[1:2] == ['--words'] and len(sys.argv) == 4 else main(*sys.argv[1:]) if len(sys.argv) == 5 else print(__doc__)
