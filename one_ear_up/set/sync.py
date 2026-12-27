"""How late are the captions? Live ones can be five seconds behind. Given ears that can say when each word was (or a program that can: "timing", in settings.json), the set listens to half a minute, finds each caption's
first words in it, and sees how far apart they are."""
import json, os, re, statistics, subprocess, tempfile, wave
import speech, words
from settings import TIMING
def heard(pcm, rate=16000):
    """[(second, word)] for a stretch of 16-bit mono sound. Four processors at the most, and nothing's kept."""
    if not TIMING: return [(t, q) for t, w in speech.words(pcm, rate) for q in words.W(w)]
    with tempfile.NamedTemporaryFile(suffix='.wav', dir='/dev/shm') as f:
        with wave.open(f.name, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm)
        o = subprocess.run(['nice', '-n', '10', os.path.expanduser(TIMING), f.name], capture_output=True, text=True, timeout=60).stdout
    return [(float(m[1]), q) for l in o.splitlines() if (m := re.match(r'\s*([\d.]+)\s+(\S.*)', l)) for q in words.W(m[2])]
def late(H, captions):
    """How many seconds the captions run behind the speech (less than nothing if they're early), or None if we can't tell. captions: [(second, words)] on the same clock as H."""
    out = []
    for t, x in captions:
        w = words.W(re.sub(r'[\[(].*?[\])]', '', words.LABEL.sub('', x)))[:4]
        if len(w) < 3: continue
        best = [a for i, (a, _) in enumerate(H) if -4 < t-a < 14 and H[i][1] == w[0] and sum(q in [z for _, z in H[i:i+6]] for q in w) >= len(w)-(len(w) > 3)]
        if best: out.append(t-min(best, key=lambda a: abs(t-a-1)))
    near = max(([b for b in out if abs(b-a) <= 1.2] for a in out), key=len, default=[])                    # half from the news and half from an advert would average to a lateness neither has: say nothing until one of them wins
    return (round(statistics.median(near), 1), len(near)) if len(near) > 2 and len(near) >= .65*len(out) else (None, len(out))
