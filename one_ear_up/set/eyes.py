"""The eyes, for when no narrator is telling us. Whatever model settings.json names looks at four stills in a row and says what happened. Four and not one, because a hand goes
up and comes down between two pictures. It can be wrong, so its lines go in {braces}, never [brackets]."""
import base64, io, json, os, re, time, urllib.request
import numpy as np
from PIL import Image
import files
from settings import EYES
URL, MODEL = (EYES or {}).get('url', '').rstrip('/'), (EYES or {}).get('model', '')
ASK = ("You describe television for somebody who can't see it. The programme is %s. %sThese %d pictures are about %d seconds apart, in order. In one sentence of at most 28 words, present tense, "
       "say what happens: who it is by how they look, exactly what they do, and any object it turns on. Say \"man\" or \"woman\" by the face and build, never by long hair, a hat or clothes; somebody from behind or far off, whose face you can't see, is a \"person\". Say only what the pictures show, not what the words suggest. If the place changes, tell the later one. "
       "Never mention pictures, stills, scenes, cameras or cuts. Ignore the station's logo and any small promotion in a corner. If the whole screen is a commercial, say: Advert, and what for.")
def bare(path):
    """The still without the black bars round it."""
    im = Image.open(path); a = np.asarray(im.convert('L')).astype(float); r = np.where(np.percentile(a, 97, 1) > 28)[0]; c = np.where(np.percentile(a, 97, 0) > 28)[0]
    if len(r) > 80 and len(c) > 200: im = im.crop((c[0], r[0], c[-1]+1, r[-1]+1))
    return im
def ready(path): im = bare(path); im.thumbnail((960, 960)); b = io.BytesIO(); im.save(b, 'JPEG', quality=92); return 'data:image/jpeg;base64,'+base64.b64encode(b.getvalue()).decode()
def slice(path, mid):
    """The upright slice of the picture that the captions were put under. All of it, if they filled the line."""
    im = bare(path).convert('RGB')
    if mid is not None: h = im.width*.27; m = min(max(mid*im.width, h), im.width-h); im = im.crop((int(m-h), 0, int(m+h), im.height))
    im.thumbnail((460, 460)); return im
def part(path, mid): b = io.BytesIO(); slice(path, mid).save(b, 'JPEG', quality=90); return 'data:image/jpeg;base64,'+base64.b64encode(b.getvalue()).decode()
def ask(content, most=110):
    """One question, pictures and words, one answer."""
    if not EYES: raise RuntimeError('there are no eyes: name some in settings.json')
    q = {'model': MODEL, 'messages': [{'role': 'user', 'content': content}], 'temperature': 0, 'max_tokens': most, 'reasoning_effort': 'minimal'}
    r = urllib.request.Request(URL+'/v1/chat/completions', data=json.dumps(q).encode(), headers={'content-type': 'application/json'})
    return json.load(files.ask(r, 45))['choices'][0]['message'].get('content') or ''
def see(paths, apart=2, title=None, said='', before='', met=()):
    more = (f'Just said: "{said[-300:]}" ' if said else '')+(f'Your last line was: "{before}" Go on from it: say "he" or "she" for somebody already met, and don\'t repeat what hasn\'t changed. If this is something else altogether, a commercial or another place with other people, forget that line. ' if before else '')
    t = ask([*({'type': 'image_url', 'image_url': {'url': ready(p)}} for p in paths), {'type': 'text', 'text': ASK % ((f'"{title}"' if title else 'not known')+(f', and so far it has had in it {"; ".join(met)}' if met else ''), more, len(paths), apart)}])
    t = re.sub(r'\s+', ' ', t).strip().replace('{', '(').replace('}', ')')
    if re.match(r"(the user|we (need|have|are|should)|i (need|should|must|have to)|okay|let me|let's|so,? (the user|we))\b", t, re.I) or re.search(r"describe television|can't see it|programme is|\b28 words", t): return 'ADVERT: something' if re.search('commercial|advert', t, re.I) else '?'      # its thinking, come out as the answer; if it's thinking about a commercial, that's an answer
    if m := re.match(r"(?:the|these) (?:images?|stills?|pictures?|screens?|frames?) (?:shows?|are|is|depicts?) ", t, re.I):              # talking about the stills instead of what's in them
        t = t[m.end():]; t = 'ADVERT: '+t if re.search(r'\b(?:advert|commercial)', t, re.I) else "ADVERT: the station's own trailers" if title and re.search(r'\bnot (?:from )?'+re.escape(title), t, re.I) else t[:1].upper()+t[1:]
    if re.match(r'the (?:advert(?:isement)?|commercial) (?:shows?|is|has|for)\b|the (?:screen|scene|view) (?:cuts|shifts|changes) to an? (?:\w+ ){0,2}(?:advert(?:isement)?|commercial)(?: (?:for|break)\b|[.,])', t, re.I): t = 'ADVERT: '+t                    # it says so itself, only not first
    if re.match(r'advert', t, re.I): return 'ADVERT: '+re.sub(r'^\W*(?:for\b)?\W*', '', t[6:])
    P = re.split(r'(?<=[.!?])\s+(?=[A-Z])', t); t = ' '.join(P[:1] if len(P[0].split()) > 24 else P[:2])                   # it was asked for one sentence; two short ones will do
    return t if t[-1:] in '.!?"' else t.rsplit('. ', 1)[0]+'.' if '. ' in t else t+'.' if t else ''
SMALL = set('a an the of in on at to and or with by from is are was were while as their his her its they he she it there this that who some appears appear appearing seems wearing shown displayed visible room setting scene background screen image television programme'.split())
gist = lambda t: {re.sub(r'(ing|es|s|ed)$', '', w) for w in re.findall(r"[a-z']+", t.lower())}-SMALL
def same(a, b):
    """Would it only be saying the last thing again?"""
    a, b = gist(a), gist(b); return bool(a and b) and len(a & b) >= .6*min(len(a), len(b))
def far(a, b):
    """How different two moments look, 0 to about 100: the colours, wherever they are in the picture, and roughly where they are."""
    if a is None or b is None: return 99.
    place = float(np.abs(a.reshape(6, 3, 8, 4, 3).mean((1, 3))-b.reshape(6, 3, 8, 4, 3).mean((1, 3))).mean()); hue = float(np.abs(np.sort(a.reshape(-1, 3), 0)-np.sort(b.reshape(-1, 3), 0)).mean())
    return .4*place+.6*hue
class Watcher:
    """Decides which moments are worth a look. frames: {quarter-second: 18x32x3}, said: [(when, words)], both in the same seconds."""
    def __init__(s): s.last, s.then, s.words, s.selling = -99., None, [], False
    def worth(s, t, frames, said):
        at = lambda a, b: (lambda F: np.mean(F, 0) if F else None)([frames[i] for i in range(int(a*4), int(b*4)+1) if i in frames])
        here = at(t-.5, t+.5)
        if here is None or t-s.last < 12 or here.mean() < 12 or here.std() < 6: return False                     # too soon, or a dark or empty screen
        a, b = at(t-.75, t-.25), at(t+.25, t+.75)
        if a is not None and b is not None and far(a, b) > 9: return False                                       # on a cut: a moment later will be clearer
        quiet = not any(x < t+1.5 and x+.33*len(w.split())+1 > t-3.5 for x, w in said); new = far(here, s.then)
        return t-s.last >= 40 or (quiet and new > 5) or (new > 14 and far(at(t-4, t-2), here) < 7)
    def look(s, t, pic, frames, title=None, said=(), cast=None):
        """pic(t) is the still at a moment. Four of them, back to the last look or sixteen seconds, whichever is nearer. Gives (when, what, whose names are in it)."""
        gap = 2*int(max(2, min((t-s.last)/3, 5))//2); T = [x for x in (t-3*gap, t-2*gap, t-gap, t) if x >= 0 and os.path.exists(pic(x))]
        s.last = t; s.then = np.mean([frames[i] for i in range(int(t*4)-2, int(t*4)+3) if i in frames], 0)
        w = see([pic(x) for x in T], gap, title, ' '.join(x for a, x in said if t-30 < a < t+1), ' '.join(s.words[-2:]), cast.met(t) if cast else ())
        if w == '?': s.last = t-10; return None                                                       # look again in a moment
        s.selling = w.startswith('ADVERT')
        if not w or (not w.startswith('ADVERT') and any(same(w, x) for x in s.words[-2:])): return None
        used = []
        if cast and not w.startswith('ADVERT'): w, used = cast.name(w, [pic(x) for x in T[-3:]])
        s.words = [] if w.startswith('ADVERT') else (s.words+[w])[-4:]; return max(0, t-gap), w, used
