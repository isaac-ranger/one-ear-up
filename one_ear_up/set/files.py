"""The few things everything here does with a file, a name or a model's address, done once."""
import json, os, re, threading, unicodedata, urllib.parse, urllib.request
def load(p, d=None):
    try:
        with open(p, encoding='utf-8') as f: return json.load(f)
    except Exception: return d
def save(p, x):
    """Written to one side and then put in its place, so nobody ever reads half of one. If it can't be written (a full disk), the one that was there stays."""
    n = f'{p}.{os.getpid()}-{threading.get_ident()}.new'
    try:
        with open(n, 'w', encoding='utf-8') as f: json.dump(x, f, ensure_ascii=False)
        os.replace(n, p)
    except BaseException:
        try: os.remove(n)
        except OSError: pass
        raise
def called(name):
    """Somebody's name, as their seat is called: any alphabet, small letters, nothing a folder could trip over."""
    return ''.join(c for c in unicodedata.normalize('NFC', name.lower()) if c in ' _-' or unicodedata.category(c)[0] in 'LMN').strip()[:24] or 'somebody'
def line(text):
    """What somebody typed, on one line and with nothing in it that could steer another person's screen."""
    return ''.join(c for c in re.sub(r'\s+', ' ', text).strip() if unicodedata.category(c) not in ('Cc', 'Cs'))
def ask(request, timeout):
    """A model on this machine is asked directly, whatever the environment says about proxies: the pictures aren't to go round by somebody else's."""
    if urllib.parse.urlsplit(request.full_url).hostname in ('127.0.0.1', 'localhost', '::1'): return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=timeout)
    return urllib.request.urlopen(request, timeout=timeout)
