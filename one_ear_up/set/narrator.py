"""Lifts the narrator out of a described programme.
Some stations send a second soundtrack for people who can't see the picture: the ordinary sound, turned down a little, with somebody telling
what's on the screen. Take the ordinary soundtrack away from it, frequency by frequency, and she's what is left."""
import numpy as np
from scipy.signal import correlate, istft, stft
R = 16000

def step(M, v):
    """How many samples apart the two soundtracks are, and how well they agree (0 to 1). It differs from station to station and then holds."""
    m = M[:, :3].sum(1); c = correlate(v, m, 'full', method='fft'); k = int(c.argmax())
    return k-(len(m)-1), float(c[k]/(np.sqrt(float((v**2).sum())*float((m**2).sum()))+1e-9))

def lift(M, v, apart):
    """M: ordinary sound [n, channels]. v: the described track [n]. Gives (the narrator alone, [(from, to) in seconds of v])."""
    late = max(0, apart)
    if apart < 0: M = M[-apart:]
    elif apart > 0: v = v[apart:]
    n = min(len(M), len(v)); M, v = M[:n], v[:n]
    f, _, V = stft(v, R, nperseg=1024, noverlap=768)
    X = np.stack([stft(M[:, k], R, nperseg=1024, noverlap=768)[2] for k in range(M.shape[1]) if M[:, k].std() > 1e-5] or [np.zeros_like(V)])
    T, H, E = V.shape[1], 64, np.zeros_like(V)                 # a second or so at a time, looking a second either side
    for a in range(0, T, H):
        lo, hi, b = max(0, a-H), min(T, a+2*H), min(T, a+H)
        x = X[:, :, lo:hi].transpose(1, 2, 0); xh = np.conj(x.transpose(0, 2, 1)); A = xh@x
        A += np.eye(x.shape[2])[None]*(1e-3*np.trace(A, axis1=1, axis2=2).real[:, None, None]/x.shape[2]+1e-9)
        k = np.linalg.solve(A, xh@V[:, lo:hi, None]); E[:, a:b] = V[:, a:b]-(X[:, :, a:b].transpose(1, 2, 0)@k)[:, :, 0]
    band = (f > 180) & (f < 4000); e = np.sqrt((np.abs(E[band])**2).mean(0)); s = np.sqrt((np.abs(V[band])**2).mean(0))
    on = (e > max(3*np.percentile(e, 25), 2e-4)) & (e > .5*s); fr = 256/R; out = []; i = 0
    while i < len(on):
        if not on[i]: i += 1; continue
        j = last = i; gap = 0
        while j < len(on) and gap*fr < .7:
            if on[j]: last = j; gap = 0
            else: gap += 1
            j += 1
        if (last-i)*fr > .55 and on[i:last+1].mean() > .35: out.append((max(0, i*fr-.25)+late/R, last*fr+.3+late/R))
        i = j
    w = istft(E, R, nperseg=1024, noverlap=768)[1][:n]
    return (np.concatenate([np.zeros(late, w.dtype), w]) if late else w), out
