#!/usr/bin/env python3
"""A window on the sofa: the picture, the light it throws, the story as it comes in, and what everybody says in the margin. This machine only.
Put your name in and you're on the sofa too, and what you type is pinned to that moment, the same as anybody's. Without a name you're only looking.
http://127.0.0.1:18897/, unless settings.json names another port."""
import http.server, json, os, re, subprocess, sys, time
sys.path.insert(0, HERE := os.path.dirname(os.path.realpath(__file__))); import words
from files import called, line, load, save
from settings import HOME, PAGE as PORT
def rows(p):
    try: return [json.loads(l) for l in open(p) if l.endswith('\n')]
    except OSError: return []
def state():
    s = load(HOME+'/now.json', {}) or {}; now = time.time(); g = load(HOME+'/guide.json', {}) or {}
    ch = s.get('channel', ''); q = lambda c: (g.get(c) or {}).get('shows', [])                      # what's next here, and then what's starting soon anywhere else
    here = [(a, ch, t) for a, m, t in q(ch) if now < a < now+3*3600][:3]; nxt = here+sorted((a, c, t) for c in g if c != ch for a, m, t in q(c) if now < a < now+3600)[:7-len(here)]
    out = {'on': False, 'next': [[time.strftime('%-I:%M', time.localtime(a)), c, t] for a, c, t in nxt]}
    if not s.get('show') or not os.path.exists(f"{HOME}/shows/{s['show']}/light.txt"): return out       # nothing yet, or somebody's cleared it away
    d = f"{HOME}/shows/{s['show']}"; L = rows(d+'/lines.jsonl'); told = s.get('told', 0); K = words.names(L); N = [{**m} for m in rows(d+'/margin.jsonl') if m['t'] <= told+1]
    Q = open(d+'/light.txt').read().split(); r = s.get('reels', [[0, 0, 0]])[-1]; i = int(r[2]+(told-r[0])*4)
    seats = []
    for f in sorted(os.listdir(HOME+'/seats')):
        x = load(f'{HOME}/seats/{f}')
        if f.endswith('.json') and x and x.get('show') == s['show'] and not x.get('left') and now-x['when'] < 600: seats.append([f[:-5], words.mm(x['t'])])
    def still(t): r = ([q for q in s.get('reels', []) if q[0] <= t+.01] or [[0, 0, 0]])[-1]; return r[1]+int(max(0, t-r[0])//2)
    pic = still(told); lo = told-900
    out.update(on=bool(s.get('on')) and now-os.stat(HOME+'/now.json').st_mtime < 45, why=s.get('why'), show=s['show'], channel=s['channel'], name=s['name'], title=s.get('title'), told=words.mm(told), pic=pic, light=Q[max(0, i-8):i] or ['101418'], seats=seats,
        story=[{'at': words.mm(p['t']), 'kind': p['kind'], 'text': p['text'], 'who': p.get('who'), 'pic': still(min(p['pic'], told)), 'id': f"{p['t']}{p['kind']}{p.get('who', '')}{p['text'] if p['kind'] == 'note' else ''}"}
            for p in words.paras([l for l in L if l['t'] > lo], [n for n in N if n['t'] > lo], K, {w.lower(): w for w in K})])
    return out
def sit(who, up=False):
    """Somebody at the page, with a name: they're where the set is, and it stays on for them. Gives back what's wrong, if anything is."""
    s = load(HOME+'/now.json', {}) or {}; f = f'{HOME}/seats/{who}.json'; x = load(f) or {}; now = time.time()
    if not s.get('show'): return "There's nothing on."
    if x and not x.get('page') and not x.get('left') and now-x.get('when', 0) < 600 and x.get('show') == s['show']: return f"Somebody's already on the sofa as {who}. You'll want another name."
    if up: return x and save(f, {**x, 'left': True})
    x = x if x.get('page') and x.get('show') == s['show'] else {'show': s['show'], 'n': 0, 'notes': [], 'page': True}; x.pop('left', None); os.makedirs(HOME+'/seats', exist_ok=True); save(f, {**x, 't': s.get('told', 0), 'when': now})
def say(who, text):
    """Said by whoever's at the page, by way of `tv say`, so @4:12 works here as well."""
    if wrong := sit(who): return wrong
    q = subprocess.run([sys.executable, HERE+'/tv', 'say', text], env={**os.environ, 'TV_AS': who, 'TV_PAGE': '1'}, capture_output=True, text=True, timeout=20); return None if q.returncode == 0 else (q.stdout.strip() or "That didn't go in.")
PAGE = r"""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>The set</title><style>
:root{--glow:#1a2230}*{box-sizing:border-box}html,body{margin:0;height:100%}body{background:#0b0d12;color:#e9e3d6;font:17px/1.55 system-ui,'DejaVu Sans',sans-serif;overflow:hidden}
#wash{position:fixed;inset:-10%;background:radial-gradient(ellipse 62% 70% at 30% 42%,var(--glow),transparent 72%);opacity:.62;transition:background 0s;filter:saturate(1.25)}
main{position:relative;display:grid;grid-template-columns:minmax(0,1.15fr) minmax(360px,1fr);gap:40px;height:100%;padding:36px 40px}
.left{display:flex;flex-direction:column;min-height:0}h1{font:600 30px/1.15 Georgia,serif;margin:0 0 4px;text-wrap:balance}.sub{color:#b9b2a3;margin:0 0 20px}
.tube{position:relative;border-radius:26px;overflow:hidden;background:#000;box-shadow:0 0 0 10px #2a211a,0 0 0 13px #15100c,0 0 90px 10px var(--glow);aspect-ratio:16/9;max-height:62vh;max-width:100%;margin:12px auto 0 13px;width:calc(100% - 26px)}
.tube img{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;opacity:0;transition:opacity .5s}.tube img.on{opacity:1}
.sofa{margin:34px 0 0;display:flex;flex-wrap:wrap;gap:8px 20px;color:#cfc8b8}.sofa b{font-weight:600}
.next{margin:auto 0 0;padding-top:18px;color:#a39c8d;font-size:15px}.next span{display:inline-block;margin:0 18px 2px 0;white-space:nowrap}.next i{font-style:normal;color:#d8cfbb}
.right{display:flex;flex-direction:column;min-height:0}#story{overflow:auto;min-height:0;flex:1;padding:4px 14px 34vh 0;scrollbar-width:thin;scrollbar-color:#3a3f4b transparent}
#story p{margin:0;white-space:pre-line}#story>div{display:grid;grid-template-columns:138px 1fr;gap:0 16px;margin:0 0 16px;align-items:start}
.shot{appearance:none;border:0;padding:0;background:none;cursor:zoom-in;position:relative;display:block;width:138px;border-radius:7px;line-height:0;color:inherit}.shot img{width:138px;height:78px;object-fit:cover;border-radius:7px;background:#000}
.shot time{position:absolute;left:5px;bottom:5px;font:12px/1 system-ui,sans-serif;font-variant-numeric:tabular-nums;color:#fff;background:#000a;padding:3px 5px;border-radius:4px}.shot:focus-visible,#big button:focus-visible{outline:2px solid #f2d99b;outline-offset:3px}
.seen{color:#f2d99b;font-family:Georgia,serif;font-size:18px}.look{color:#c9d3e6;font-family:Georgia,serif;font-size:18px}.who{font-weight:600;color:#9fb4d8}.look::before{content:'looks like: ';font:13px system-ui,sans-serif;color:#8f99ad}
.note{color:#0c0e12;background:var(--c);border-radius:12px;padding:8px 13px;grid-column:2;width:fit-content;max-width:100%}.note b{display:block;font-size:13px;opacity:.75}
.sign{font:600 20px Georgia,serif;color:#fff;grid-column:2}
#talk{display:flex;flex-wrap:wrap;gap:8px;padding:14px 14px 0 0}#talk input{font:17px/1.3 system-ui,'DejaVu Sans',sans-serif;color:#f4efe4;background:#1a1e27;border:1px solid #3a4150;border-radius:10px;padding:11px 14px;min-width:0}#who{width:9.5em;flex:none}#say{flex:1 1 14em}#talk input::placeholder{color:#9a9486}
#talk button{font:600 16px system-ui,sans-serif;color:#14110a;background:#f2d99b;border:0;border-radius:10px;padding:11px 18px;cursor:pointer}#talk :focus-visible{outline:2px solid #f2d99b;outline-offset:2px}#talk p{flex:1 0 100%;margin:0;color:#b9b2a3;font-size:15px;min-height:1.5em}
#big{border:0;padding:0;margin:auto;background:none;color:#e9e3d6;width:min(1200px,94vw);max-height:96vh}#big::backdrop{background:#05070be8}#big img{display:block;width:100%;max-height:78vh;object-fit:contain;border-radius:10px;background:#000}
#big p{margin:14px 4px 10px;font-size:18px;max-width:70ch}#big nav{display:flex;gap:10px;align-items:center;color:#a39c8d}#big button{font:15px system-ui,sans-serif;color:#e9e3d6;background:#232833;border:0;border-radius:8px;padding:9px 14px;cursor:pointer}#big button:last-child{margin-left:auto}
@media(max-width:900px){body{overflow:auto}main{display:block;height:auto;padding:20px}#story{padding:26px 0 0}#talk{position:sticky;bottom:0;background:#0b0d12;padding:12px 0}.next{padding:22px 0}}
</style><div id=wash></div><main><section class=left><h1 id=t>The set</h1><p class=sub id=s></p><div class=tube><img><img></div><div class=sofa id=f></div><div class=next id=x></div></section><section class=right><div id=story></div><form id=talk autocomplete=off><input id=who maxlength=24 placeholder="Your name" aria-label="Your name"><input id=say maxlength=600 placeholder="Say something" aria-label="Say something"><button>Say it</button><p id=said role=status></p></form></section></main><dialog id=big><img alt=''><p></p><nav><button data-go=-1>Two seconds back</button><button data-go=1>Two seconds on</button><span></span><button data-go=0>Close</button></nav></dialog><script>
const C={cairn:'#f0b35a',isaac:'#8fcf9b',pi:'#a9a4f2',builder:'#6fc9c4',rowan:'#eeb1b8'},ink=n=>Object.hasOwn(C,n)?C[n]:`hsl(${[...n].reduce((h,c)=>(h*31+c.codePointAt(0))%360,7)} 62% 74%)`,$=q=>document.querySelector(q),E=s=>s.replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));let was='',shown=-1,lights=[],top_=0;
const imgs=document.querySelectorAll('.tube img');function put(src){const n=imgs[1-top_];n.onload=()=>{n.classList.add('on');imgs[top_].classList.remove('on');top_=1-top_};n.src=src}
const kept=new Map,mark=t=>E(t).replace(/\[([^\]]+)\]/g,'<span class=seen>$1</span>').replace(/\{([^}:]+):\}/g,'<b class=who>$1</b>').replace(/\{([^}]+)\}/g,'<span class=look>$1</span>');
function block(p,show){let n=kept.get(p.id);if(!n){n=document.createElement('div');n.innerHTML=p.kind==='note'?`<p class=note style="--c:${ink(p.who)}"><b>${E(p.who)}</b><span></span></p>`:p.kind==='sign'?'<p class=sign></p>':`<button class=shot title="See it large"><img loading=lazy alt=""><time>${p.at}</time></button><p></p>`;
 const b=n.querySelector('.shot');if(b)b.onclick=()=>open_(show,n.p);kept.set(p.id,n)}
 if(n.was!==p.text){n.was=p.text;const t=n.querySelector('.note span')||n.querySelector('p');t.innerHTML=p.kind==='said'||p.kind==='seen'||p.kind==='look'?mark(p.text):E(p.text)}
 const i=n.querySelector('img');if(i&&(!n.p||n.p.pic!==p.pic))i.src=`pic/${show}/${p.pic}`;n.p=p;return n}
const big=$('#big');let at=[0,0,0];function open_(show,p){at=[show,p.pic,p.pic];big.querySelector('p').innerHTML=mark(p.text);step(0);big.showModal()}
function step(d){at[1]=Math.max(0,Math.min(shown,at[1]+d));big.querySelector('img').src=`pic/${at[0]}/${at[1]}`;const k=(at[1]-at[2])*2;big.querySelector('nav span').textContent=k?`${Math.abs(k)} seconds ${k<0?'before':'after'}`:''}
big.onclick=e=>{const g=e.target.dataset.go;if(g==='0'||e.target===big)big.close();else if(g)step(+g)};big.onkeydown=e=>{if(e.key==='ArrowLeft')step(-1);if(e.key==='ArrowRight')step(1)};
let stuck=false;const who=$('#who'),line=$('#say'),said=$('#said'),post=(p,x)=>fetch(p,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(x)});let name=localStorage.sat||'',busy=false;who.value=name;
const tell=()=>{said.textContent=name?`You're on the sofa as ${name}.`:"Put your name in to sit down. Until then you're only looking."};tell();
who.onchange=()=>{const was=name;name=who.value.trim();localStorage.sat=name;if(was&&was!==name)post('leave',{who:was});tell();go()};who.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();line.focus()}};
$('#talk').onsubmit=async e=>{e.preventDefault();if(!name){who.focus();return}const text=line.value.trim();if(!text||busy)return;busy=true;try{const r=await(await post('say',{who:name,text})).json();if(r.wrong)said.textContent=r.wrong;else{line.value='';tell();go()}}catch(e){said.textContent="That didn't go in. Try it again."}busy=false};
addEventListener('pagehide',()=>{if(name)navigator.sendBeacon('leave',new Blob([JSON.stringify({who:name})],{type:'application/json'}))});
let stirred=Date.now();for(const e of['pointermove','pointerdown','keydown','wheel','touchstart'])addEventListener(e,()=>{stirred=Date.now()},{passive:true});
async function go(){try{const awake=!document.hidden&&Date.now()-stirred<3*3600e3,d=await(await(name&&awake?post('now',{who:name}):fetch('now'))).json();   // a tab nobody's looking at, or nobody's touched for three hours, isn't somebody on the sofa
 if(d.wrong){said.textContent=d.wrong;stuck=true}else if(name&&!awake){said.textContent='Still there? Move the mouse and you\'re back on the sofa.';stuck=true}else if(stuck){stuck=false;tell()}
 $('#t').textContent=d.title||(d.show?d.name:'The set is off');$('#s').textContent=d.on?`Channel ${d.channel}, off your own aerial · ${d.told} in`:d.show?`The set's off now${d.why?': '+d.why:''}. This is where it got to.`:'Nobody has it on.';
 $('#f').innerHTML=d.on?(d.seats&&d.seats.length?'On the sofa: '+d.seats.map(([n,t])=>`<span><b style="color:${ink(n)}">${E(n)}</b> at ${t}</span>`).join(''):'Nobody on the sofa just now.'):'';
 $('#x').innerHTML=(d.next||[]).map(([a,c,t])=>`<span>${a} <i>${E(t)}</i> ${c}</span>`).join('');
 if(d.show&&d.pic!==shown){shown=d.pic;put(`pic/${d.show}/${d.pic}`)}if(d.light)lights=d.light;
 const now_=JSON.stringify(d.story||[]);if(now_!==was){const b=$('#story'),end=was===''||b.scrollTop+b.clientHeight>b.scrollHeight-innerHeight*.55,first=was==='';was=now_;b.replaceChildren(...(d.story||[]).map(p=>block(p,d.show)));if(end){const l=b.lastElementChild;l&&b.scrollTo({top:l.offsetTop+l.offsetHeight-b.clientHeight*.72,behavior:first?'auto':'smooth'})}}
}catch(e){$('#s').textContent='The page has lost the set for a moment.'}}
setInterval(()=>{if(lights.length)document.documentElement.style.setProperty('--glow','#'+(lights.length>1?lights.shift():lights[0]))},250);go();setInterval(go,2000);
</script>"""
class H(http.server.BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def send(s, b, t, keep='no-store', code=200): s.send_response(code); s.send_header('content-type', t); s.send_header('content-length', str(len(b))); s.send_header('cache-control', keep); s.send_header('x-frame-options', 'DENY'); s.send_header('x-content-type-options', 'nosniff'); s.end_headers(); s.wfile.write(b)
    def ours(s): return s.headers.get('host', '').split(':')[0] in ('127.0.0.1', 'localhost')
    def do_POST(s):
        """Only this page may: another site can't send JSON here without asking first, and nobody answers if it asks."""
        n = s.headers.get('content-length', ''); n = int(n) if n.isdigit() else 0; o = s.headers.get('origin')
        if not s.ours() or (o and o != 'http://'+s.headers['host']) or s.headers.get('content-type') != 'application/json' or not 0 < n < 9000: return s.send(b'no', 'text/plain', code=403)
        try: x = json.loads(s.rfile.read(n)); who = str(x.get('who') or '').strip(); who = called(who) if any(c.isalnum() for c in who) else ''; text = line(str(x.get('text') or ''))[:600]
        except (ValueError, AttributeError): return s.send(b'no', 'text/plain', code=400)
        try:
            wrong = 'Who are you? Your name goes in first.' if not who else sit(who) if s.path == '/now' else sit(who, up=True) if s.path == '/leave' else (say(who, text) if text else 'Say what?') if s.path == '/say' else 'nothing here'
            s.send(json.dumps({**(state() if s.path == '/now' else {}), **({'wrong': wrong} if wrong else {})}, ensure_ascii=False).encode(), 'application/json')
        except (BrokenPipeError, ConnectionResetError): pass
    def do_GET(s):
        if not s.ours(): return s.send(b'no', 'text/plain', code=403)
        try:
            if s.path == '/': return s.send(PAGE.encode(), 'text/html; charset=utf-8')
            if s.path == '/now': return s.send(json.dumps(state(), ensure_ascii=False).encode(), 'application/json')
            if (m := re.fullmatch(r'/pic/([\w.-]+)/(\d+)', s.path)) and '..' not in m[1]:
                for i in range(int(m[2]), max(-1, int(m[2])-4), -1):
                    p = f'{HOME}/shows/{m[1]}/pic/{i:05d}.jpg'
                    if os.path.exists(p): return s.send(open(p, 'rb').read(), 'image/jpeg', 'max-age=3600')
        except (BrokenPipeError, ConnectionResetError): return
        s.send(b'nothing here', 'text/plain', code=404)
if __name__ == '__main__':
    if len(sys.argv) > 1: print(__doc__); sys.exit()
    try: door = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), H)
    except OSError as e: sys.exit(f"Port {PORT} is taken. If that isn't a page like this one, put another number in settings.json, as \"page\". ({e.strerror})")
    print(f'http://127.0.0.1:{PORT}/', flush=True); door.serve_forever()
