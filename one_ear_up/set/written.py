"""What somebody's saying, when it's written under them on the picture. A winemaker spoke French for a minute with the English along the bottom, and the station's captions had nothing. So the talk
goes in with the talk. A shop sign or an awning doesn't: that's for whoever gets up to look. Tesseract, about a fortieth of a second a still. No model."""
import difflib, io, os, re, subprocess
import numpy as np
from PIL import Image
import words
def bands(path):
    """The bottom of the picture in black on white, only what's plain white there; three ways, because bright ground and thin letters want different cuts."""
    im = Image.open(path).convert('RGB'); w, h = im.size; im = im.crop((int(w*.08), int(h*.70), int(w*.92), int(h*.97))).resize((int(w*.84)*2, int(h*.27)*2), Image.BICUBIC); A = np.asarray(im).astype(np.int16); lo, hi = A.min(2), A.max(2); grey = hi-lo < 48
    return [Image.fromarray((255-np.where(grey, np.clip((lo-c)*k, 0, 255), 0)).astype('uint8')) for c, k in ((195, 9), (222, 12), (150, 3))]
def rows(im):
    """Whole lines in the middle of the picture, all of a size: that's how a translation is set. A name under a face sits to one side. [(height, [(left, right, height, how sure, word)])]"""
    b = io.BytesIO(); im.save(b, 'BMP'); L = {}; keep = []
    out = subprocess.run(['tesseract', 'stdin', 'stdout', '--psm', '6', '-l', 'eng', 'tsv'], input=b.getvalue(), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=20, env={**os.environ, 'OMP_THREAD_LIMIT': '1'}).stdout.decode('utf-8', 'replace')
    for l in out.splitlines()[1:]:
        q = l.split('\t')
        if len(q) > 11 and re.search('[A-Za-z0-9]', q[11]) and float(q[10]) > 30: L.setdefault(tuple(q[2:5]), []).append((int(q[6]), int(q[6])+int(q[8]), int(q[9]), float(q[10]), q[11]))
    for R in L.values():
        while R and (R[0][3] < 60 or len(R[0][4]) == 1 and R[0][4] not in 'AIa'): R.pop(0)       # specks at the ends of a line
        while R and R[-1][3] < 60 and len(R[-1][4]) < 3: R.pop()
        if R and abs((R[0][0]+R[-1][1])/2/im.width-.5) < .06 and im.height*.115 < (tall := float(np.median([r[2] for r in R]))) < im.height*.34: keep.append((tall, R))
    return keep if keep and max(t for t, _ in keep) < 1.6*min(t for t, _ in keep) else []
def known(x): return x in words.english() or re.sub(r"('s|s|es|ed|ing|n't|'\w+)$", '', x) in words.english() or x.isdigit()
def read(path):
    """(words, how much of it is plainly words), or None."""
    best = None
    for im in bands(path):
        if not .002 < (np.asarray(im) < 128).mean() < .2: continue                           # nothing there, or a white wall
        R = [r for _, l in rows(im) for r in l]; text = re.sub(r'^[^\w"“(]+|[^\w.,!?:;"”)…-]+$', '', ' '.join(r[4] for r in R)); W = [x for x in words.W(text) if len(x) > 1 or x in 'ai']
        if not W or sum(map(known, W)) < .6*len(W) or float(np.mean([r[3] for r in R])) < 68 or len(W) == 1 and (len(W[0]) < 4 or text[-1:] not in '.!?'): continue
        n = sum(r[3]/100*len(r[4])*(1 if all(map(known, words.W(r[4]))) else .3) for r in R)-3*len(re.findall(r"\w[’'.,]\w{3,}|\s\W\s", text))
        if best is None or n > best[1]: best = (text, n)
    return best
def talk(text):
    """Is it somebody talking? Not a telephone number, a credit, or a page of small print."""
    W = text.split(); big = [x for x in W[1:] if len(re.sub(r'\W', '', x)) > 3]
    if len(W) > 24 or re.search(r'\d{3}\W{0,2}\d{3,4}\b.*\d|\bwww\b|\.(?:com|org|net|gov|co)\b|\bNOW!|All Rights', text): return False
    return text[-1:] in '.!?,:' or sum(x[:1].isupper() for x in big) <= .5*len(big) and len(set(words.W(text)) & SMALL) > 1
SMALL = set('a an the and or but if so of in on at to for from by with as is are was were be been am i you he she it we they me him her us them my your his our their this that who what not no do does did have has had will would can could there here all'.split())
def close(a, b): a, b = ' '.join(words.W(a)), ' '.join(words.W(b)); return bool(a and b) and (difflib.SequenceMatcher(None, a, b).ratio() > .7 or a in b or b in a)
class Reader:
    """A still at a time, in order. Gives a line once it's gone off the screen: (when it came on, the best reading of it)."""
    def __init__(s): s.now = None
    def step(s, t, path, spoken):
        """spoken: the station's own captions have words just here, so it's not for us."""
        try: r = None if spoken else read(path)
        except (OSError, subprocess.SubprocessError) as e: r = None; print('written:', repr(e), flush=True)      # the set goes on without us
        r = r if r and talk(r[0]) else None; was = s.now
        if r and was and close(r[0], was[1]): s.now = (was[0], *max((r, was[1:3]), key=lambda x: x[1])); return None
        s.now = (t, *r) if r else None; return was and was[:2]
class Nobody:
    """Nobody's reading what's written underneath."""
    now = None
    def step(s, *a): return None
