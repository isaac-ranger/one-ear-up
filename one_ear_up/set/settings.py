"""What's yours to say about the set, in one file: settings.json in ~/.config/one-ear-up, or wherever TV_SETTINGS points. Everything has a default. The only one you're likely to need is the box's address.

  {"box": "192.168.1.50",                  your HDHomeRun, on your own network
   "home": "~/tv",                          where the shows, the bookmarks and the margins are kept
   "you": "sam",                            who you are when you don't say (TV_AS=name says it for one command)
   "shared": true,                          more than one login keeps this home between them, by a group they're all in
   "leave": 1,                              how many tuners are always left for the rest of the house
   "page": 18897,                           the port of the page for looking in, on this machine only
   "late": {"12.2": 180},                   a station that sends its guide so many minutes early or late

 and the extras, each off until you name it:
   "eyes": {"url": "http://127.0.0.1:8080", "model": "whatever-it-calls-itself"},     a model that takes pictures and answers /v1/chat/completions, for saying what's on the screen
   "ears": {"url": "http://127.0.0.1:52625", "model": "cohere-transcribe2:nano"},     a speech reader that answers /v1/audio/transcriptions, for the narrator some stations send, and to keep
                                                                                      late captions in time. {"host": "127.0.0.1", "port": 10300} is one that speaks the Wyoming protocol: narrator only
   "timing": "/path/to/a/program",                                                    for keeping time without those: given a WAV, it prints "12.3 word" a line
   "underneath": true}                                                                Tesseract, for a translation written along the bottom of the picture
"""
import json, os, signal
WHERE = os.path.expanduser(os.environ.get('TV_SETTINGS') or '~/.config/one-ear-up/settings.json')
try: ALL = json.load(open(WHERE))
except FileNotFoundError: ALL = {}
except ValueError as e: raise SystemExit(f"{WHERE} isn't quite JSON: {e}")
if not isinstance(ALL, dict): raise SystemExit(f'{WHERE} should be one object, in curly brackets.')
if ALL.get('shared'): os.umask(0o002)                       # everything imports this, so it's true of everything
signal.signal(signal.SIGINT, signal.SIG_DFL)               # Ctrl-C just stops it
BOX = str(ALL.get('box') or 'hdhomerun.local').strip()
HOME = os.path.expanduser(os.environ.get('TV_HOME') or ALL.get('home') or '~/.local/share/one-ear-up')
EYES, EARS, TIMING, UNDERNEATH = ALL.get('eyes'), ALL.get('ears'), ALL.get('timing'), bool(ALL.get('underneath'))
try: LEAVE, PAGE, LATE = int(ALL.get('leave', 1)), int(ALL.get('page', 18897)), ALL.get('late') or {}
except (TypeError, ValueError): raise SystemExit(f'In {WHERE}, "leave" and "page" are numbers.')
