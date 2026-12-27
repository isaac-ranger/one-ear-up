"""Words out of sound, by whatever settings.json names as the ears. Two kinds: a server that answers /v1/audio/transcriptions, the way most of them do now, or one that speaks the Wyoming protocol."""
import io, json, re, socket, urllib.request, uuid, wave
import files
from settings import EARS
TIMES = bool((EARS or {}).get('url'))          # that kind can say when each word was, so it can keep the captions in time as well
def ask(pcm, rate=16000): return post(pcm, rate).get('text', '').strip() if TIMES else wyoming(pcm, rate)
def words(pcm, rate=16000):
    """[(second, word)]"""
    d = post(pcm, rate, [('response_format', 'verbose_json'), ('timestamp_granularities[]', 'word')]); return [(float(w['start']), w['word'].strip()) for w in d.get('words') or [q for s in d.get('segments') or [] for q in s.get('words') or []]]
def post(pcm, rate, more=(('response_format', 'json'),)):
    b = io.BytesIO(); edge = uuid.uuid4().hex
    with wave.open(b, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm)
    body = b''.join(f'--{edge}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in [('model', EARS.get('model', 'whisper-1')), *([('language', EARS['language'])] if EARS.get('language') else []), *more])
    body += f'--{edge}\r\nContent-Disposition: form-data; name="file"; filename="sound.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode()+b.getvalue()+f'\r\n--{edge}--\r\n'.encode()
    r = urllib.request.Request(re.sub(r'/v1/?$', '', EARS['url'].rstrip('/'))+'/v1/audio/transcriptions', data=body, headers={'content-type': f'multipart/form-data; boundary={edge}'})
    return json.load(files.ask(r, 60))
def wyoming(pcm, rate):
    s = socket.create_connection((EARS.get('host', '127.0.0.1'), int(EARS.get('port', 10300))), timeout=45); f = s.makefile('rb')
    def send(t, data=None, payload=b''): s.sendall(json.dumps({'type': t, 'data': data or {}, **({'payload_length': len(payload)} if payload else {})}).encode()+b'\n'+payload)
    fmt = {'rate': rate, 'width': 2, 'channels': 1}
    try:
        send('transcribe', {'language': EARS.get('language', 'en')}); send('audio-start', fmt)
        for i in range(0, len(pcm), 8192): send('audio-chunk', fmt, pcm[i:i+8192])
        send('audio-stop')
        while (l := f.readline()):
            h = json.loads(l); d = h.get('data') or {}
            if h.get('data_length'): d.update(json.loads(f.read(h['data_length'])))
            if h.get('payload_length'): f.read(h['payload_length'])
            if h['type'] == 'transcript': return d.get('text', '').strip()
        return ''
    finally: s.close()
