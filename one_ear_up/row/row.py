"""The back of the house: the picture, whoever's in the row along the bottom in the dark, and what's just been said.

Anybody can sit here. A seat is a name and a shape, and a shape is only something to be in the dark: the ones below were each somebody's idea of themselves.
If two of you want to be the same thing, be the same thing. The hat always goes on the end. It blocks the view. You're allowed to complain about it."""
import math, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
W, H, S = 1600, 1330, 2; PH = 930                                                                          # the screen's height; the words go under it
SHAPES = {'stones': 'five stones, a bit off plumb, with a small one on top that falls off when the film is truly bad', 'lamp': "a desk lamp, which looks at whoever's talking",
          'hare': "a small hare, one ear up and the other toward whoever's talking", 'wave': 'a wave with a little boat on it', 'sapling': 'a young alder, leaning toward the screen',
          'hat': "a very big hat, on the end, in everybody's way"}
INKS = [(242, 169, 59), (61, 205, 192), (238, 147, 168), (146, 148, 255), (206, 204, 196), (88, 194, 107), (120, 184, 242), (226, 128, 92), (212, 204, 96), (196, 142, 222)]
FACES = {'r': ('NotoSans-Regular.ttf', 'DejaVuSans.ttf', 'Arial.ttf', 'Helvetica.ttc', 'segoeui.ttf'), 'b': ('NotoSans-Bold.ttf', 'DejaVuSans-Bold.ttf', 'Arial Bold.ttf', 'arialbd.ttf', 'Helvetica.ttc'),
         'i': ('NotoSerif-Italic.ttf', 'DejaVuSerif-Italic.ttf', 'Georgia Italic.ttf', 'georgiai.ttf', 'Times.ttc')}
FOLDERS = ('/usr/share/fonts/google-noto', '/usr/share/fonts/truetype/noto', '/usr/share/fonts/truetype/dejavu', '/usr/share/fonts/dejavu-sans-fonts', '/usr/share/fonts/dejavu-serif-fonts', '/System/Library/Fonts', '/System/Library/Fonts/Supplemental', 'C:/Windows/Fonts')
_kept = {}
def F(n, s):
    """A plain face, a bold one and a slanted one, from whatever this machine has. With none of them, Pillow's own."""
    if (n, s) not in _kept:
        for q in [os.path.join(d, f) for f in FACES[n] for d in FOLDERS]+list(FACES[n]):
            try: _kept[n, s] = ImageFont.truetype(q, s); break
            except OSError: pass
        else: _kept[n, s] = ImageFont.load_default(s)
    return _kept[n, s]
def rot(P, a, c): s, k = math.sin(a), math.cos(a); return [(c[0]+(x-c[0])*k-(y-c[1])*s, c[1]+(x-c[0])*s+(y-c[1])*k) for x, y in P]
def oval(cx, cy, rx, ry, a=0, n=48): return rot([(cx+rx*math.cos(t*2*math.pi/n), cy+ry*math.sin(t*2*math.pi/n)) for t in range(n)], a, (cx, cy))
def curve(P, n=14):                                                                               # a smooth line through some points
    P = [P[0]]+P+[P[-1]]; out = []
    for p0, p1, p2, p3 in zip(P, P[1:], P[2:], P[3:]):
        for i in range(n):
            t = i/n; out.append(tuple(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3) for a, b, c, d in zip(p0, p1, p2, p3)))
    return out+[P[-1]]
def outline(shape, toward=0, lean=False, down=False, bad=False):
    """Polygons, from the seat back at 0 (negative is higher). toward: which side somebody's talking on (-1, 0, 1). lean: it's this one talking.
    down: the top stone's off. bad: the film is."""
    if shape == 'stones':
        out = [oval(dx, -y, rx, ry, a) for dx, y, rx, ry, a in ((0, 20, 92, 34, .02), (9, 74, 78, 28, -.05), (-6, 121, 63, 24, .06), (5, 161, 48, 20, -.04), (-3, 195, 36, 17, .05))]
        return out+[oval(122, -36, 25, 17, .42) if down else oval(4, -224, 22, 15, -.08)]
    if shape == 'lamp':                                                                          # a desk lamp: two arms and a shade, which looks at whoever's talking
        t = toward or .35; el = (-58, -118); hd = (10+34*t, -196 if not lean else -212)
        bar = lambda a, b, w: [(a[0]+w*(b[1]-a[1])/math.dist(a, b), a[1]-w*(b[0]-a[0])/math.dist(a, b)), (b[0]+w*(b[1]-a[1])/math.dist(a, b), b[1]-w*(b[0]-a[0])/math.dist(a, b)), (b[0]-w*(b[1]-a[1])/math.dist(a, b), b[1]+w*(b[0]-a[0])/math.dist(a, b)), (a[0]-w*(b[1]-a[1])/math.dist(a, b), a[1]+w*(b[0]-a[0])/math.dist(a, b))]
        shade = rot([(hd[0]-19, hd[1]-26), (hd[0]+19, hd[1]-26), (hd[0]+66, hd[1]+54), (hd[0]-66, hd[1]+54)], -.95*t if not lean else -.4, hd)
        return [oval(0, 8, 84, 26), bar((6, 0), el, 8), bar(el, hd, 7), oval(*el, 14, 14), shade, oval(hd[0], hd[1], 25, 25), rot([(hd[0]-9, hd[1]-44), (hd[0]+9, hd[1]-44), (hd[0]+9, hd[1]-20), (hd[0]-9, hd[1]-20)], -.95*t if not lean else -.4, hd)]
    if shape == 'hare':                                                                            # a small hare: one ear straight up, the other cocked toward whoever's talking
        t = toward or 1; e = lambda a, L, w, c: rot(curve([(c[0]-w*.45, c[1]), (c[0]-w, c[1]-L*.45), (c[0]-w*.55, c[1]-L*.88), (c[0], c[1]-L), (c[0]+w*.55, c[1]-L*.88), (c[0]+w, c[1]-L*.45), (c[0]+w*.45, c[1])]), a, c)
        return [oval(0, 22, 86, 58), oval(0, -62, 47, 43), oval(-24*1, -44, 26, 22), oval(24, -44, 26, 22), e(-.05*t, 128, 17, (-17*t, -92)), e(1.02*t if toward else .72*t, 112, 17, (22*t, -88))]
    if shape == 'wave':                                                                               # a curling wave with a little boat on its crest
        d = 9 if lean else 0; w = curve([(-150, 40), (-128, 6), (-104, -38), (-72, -88), (-30, -128), (18, -146), (62, -138), (92, -112), (99, -80), (84, -56), (62, -52), (52, -68), (63, -84), (56, -98), (30, -98), (12, -76), (10, -44), (30, -14), (72, 4), (124, 10), (150, 40)])
        a = (.16+.05*d if not bad else .95); c = (4+d, -160); hull = rot(curve([(c[0]-47, c[1]-8), (c[0]-39, c[1]+11), (c[0]-17, c[1]+22), (c[0]+17, c[1]+22), (c[0]+39, c[1]+11), (c[0]+47, c[1]-8)]), a, c)
        mast = rot([(c[0]-2.5, c[1]-74), (c[0]+2.5, c[1]-74), (c[0]+2.5, c[1]), (c[0]-2.5, c[1])], a, c); sail = rot([(c[0]+5, c[1]-72), (c[0]+42, c[1]-20), (c[0]+5, c[1]-15)], a, c); return [w, hull, mast, sail]
    if shape == 'sapling':                                                                            # an alder, leaning toward the screen: round leaves with a notch in the end, and no cones, it's too young
        k = 1.22 if lean else 1; at = lambda u: (-22+k*(14*u+78*u*u), 22-262*u+10*k*u*u); stem = [at(i/12) for i in range(13)]
        w = lambda i: 7.5-5.2*i/12; out = [[(x-w(i), y) for i, (x, y) in enumerate(stem)]+[(x+w(i), y) for i, (x, y) in reversed(list(enumerate(stem)))]]
        def leaf(u, a, L):                                                                        # a: which way it points, from straight up; L: how long
            b = at(u); st = 13; q = [(0, 0), (.34, -.10), (.47, -.38), (.45, -.70), (.27, -.97), (0, -.90), (-.27, -.97), (-.45, -.70), (-.47, -.38), (-.34, -.10), (0, 0)]
            tip = (b[0]+st*math.sin(a), b[1]-st*math.cos(a)); n = (2.2*math.cos(a), 2.2*math.sin(a))
            return [[(b[0]-n[0], b[1]-n[1]), (tip[0]-n[0], tip[1]-n[1]), (tip[0]+n[0], tip[1]+n[1]), (b[0]+n[0], b[1]+n[1])], rot([(tip[0]+L*x, tip[1]+L*y) for x, y in curve(q, 8)], a, tip)]
        up = .16 if lean else 0
        for u, a, L in ((.36, -1.15+up, 44), (.47, 1.25-up, 48), (.60, -.98+up, 50), (.70, 1.16-up, 50), (.82, -.70+up, 46), (.90, 1.12-up, 42), (1, .38, 44)): out += leaf(u, a, L)
        return out
    y = -8 if lean else 0                                                                         # the hat
    return [oval(0, 46, 128, 88), oval(0, -72+y, 47, 56), [(-26, -40), (26, -40), (34, 10), (-34, 10)], curve([(-166, -112+y), (-120, -104+y), (-60, -96+y), (0, -94+y), (60, -96+y), (120, -104+y), (166, -112+y), (150, -122+y), (70, -124+y), (0, -124+y), (-70, -124+y), (-150, -122+y), (-166, -112+y)]),
        curve([(-60, -112+y), (-57, -156+y), (-43, -196+y), (-20, -210+y), (0, -194+y), (20, -210+y), (43, -196+y), (57, -156+y), (60, -112+y)])]
def seat(sofa):
    """sofa: {name: shape or None}, in the order they sat down. Gives back [(name, shape, ink)] from left to right. Whoever didn't choose gets something nobody's being."""
    spare = [s for s in SHAPES if s not in sofa.values()]; out = []
    for i, (name, shape) in enumerate(sofa.items()): out.append((name, shape if shape in SHAPES else spare.pop(0) if spare else list(SHAPES)[i % len(SHAPES)], INKS[i % len(INKS)]))
    return [q for q in out if q[1] != 'hat']+[q for q in out if q[1] == 'hat']
nice = lambda who: ' '.join(q[:1].upper()+q[1:] for q in who.split())[:24]
def wrap(d, text, f, w):
    out = ['']
    for q in text.split():
        if d.textlength((out[-1]+' '+q).strip(), font=f) > w and out[-1]: out.append(q)
        else: out[-1] = (out[-1]+' '+q).strip()
    return out
def draw(still, said=(), row=(), down=False, line=''):
    """still: the picture's path. said: [(name, words)], oldest first, and the last is who's talking. row: from seat(). down: the top stone's off. line: what the film was saying."""
    n = max(1, len(row)); step = min(270, (W-120)/n); size = min(1.2, step/222); X = {q[0]: W/2+(i-(n-1)/2)*step for i, q in enumerate(row)}; INK = {q[0]: q[2] for q in row}
    big = Image.new('RGB', (W, H), (5, 6, 9)); im = Image.open(still).convert('RGB'); k = max(W/im.width, PH/im.height); im = im.resize((round(im.width*k), round(im.height*k)), Image.LANCZOS)
    x, y = (im.width-W)//2, (im.height-PH)//2; im = im.crop((x, y, x+W, y+PH)); big.paste(im, (0, 0)); talk = said[-1][0] if said and said[-1][0] in X else None
    m = Image.new('L', (W*S, PH*S), 0); d = ImageDraw.Draw(m); base = PH-58; rim = Image.new('L', m.size, 0)
    for i in range(7):                                                                            # the seat backs
        cx = 3+i*266; d.polygon([(px*S, py*S) for px, py in curve([(cx-124, PH+10), (cx-122, base+34), (cx-96, base+8), (cx, base), (cx+96, base+8), (cx+122, base+34), (cx+124, PH+10)])], fill=255)
    d.rectangle((0, (base+42)*S, W*S, PH*S), fill=255)
    for who, shape, _ in row:
        toward = 0 if talk in (None, who) else (1 if X[talk] > X[who] else -1)
        P = [[((X[who]+px*size)*S, (base+14+py*size)*S) for px, py in q] for q in outline(shape, toward, talk == who, down, down)]
        for q in P: d.polygon(q, fill=255)
        if who == talk:
            r = ImageDraw.Draw(rim); [r.polygon(q, fill=255) for q in P]
    m = m.resize((W, PH), Image.LANCZOS); glow = ImageChops.subtract(rim.resize((W, PH), Image.LANCZOS).filter(ImageFilter.GaussianBlur(7)).point(lambda v: min(255, int(v*2.1))), m)
    edge = ImageChops.subtract(m.filter(ImageFilter.GaussianBlur(2.2)).point(lambda v: min(255, int(v*1.7))), m)          # a little light off the screen round everybody, so nobody's lost against a dark picture
    big.paste(Image.new('RGB', (W, PH), (150, 158, 176)), (0, 0), edge.point(lambda v: int(v*.42)))
    if talk: big.paste(Image.new('RGB', (W, PH), INK[talk]), (0, 0), glow.point(lambda v: int(v*.8)))
    big.paste(Image.new('RGB', (W, PH), (5, 6, 9)), (0, 0), m); d = ImageDraw.Draw(big); y = PH+14; f, fb, fi = F('r', 40), F('b', 40), F('i', 31); rowsz = 50; cut = lambda n: d.textlength('… '+' '.join(q[-n:]), font=fi) > W-80
    q = line.split(); n = len(q)
    if said and line:                                                                             # what the film had just said, so the joke has something to stand on
        while n > 1 and cut(n): n -= 1
        d.text((36, y), ('… ' if n < len(q) else '')+' '.join(q[-n:]), font=fi, fill=(140, 143, 152)); y += 48
    elif line:
        for l in wrap(d, line, F('i', 37), W-90)[:4]: d.text((44, y), l, font=F('i', 37), fill=(158, 160, 168)); y += 54
    blocks = [(who, wrap(d, words, f, W-80-d.textlength(nice(who)+'  ', font=fb))[:3]) for who, words in said]
    while len(blocks) > 1 and sum(len(b[1]) for b in blocks)*rowsz > H-6-y: blocks = blocks[1:]     # the newest ones stay
    for who, ls in blocks:
        n = nice(who)+'  '; d.text((36, y), n, font=fb, fill=INK.get(who, (230, 230, 230))); x = 36+d.textlength(n, font=fb)
        for l in ls: d.text((x, y), l, font=f, fill=(238, 236, 230)); y += rowsz
    return big
