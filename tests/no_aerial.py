"""Try the installed One Ear Up recorder on a made-up TV station.

After installing the package, run `python tests/no_aerial.py` on a Unix host
with ffmpeg and ffprobe in PATH. Allow about half a minute and 35 MB of scratch
space. The test makes its own settings, programme, viewers and receiver in a
temporary home. It has no aerial, model, download or recorded programme.
"""

from __future__ import annotations

import fcntl
import http.server
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import urlsplit
import urllib.error
import urllib.request
import wave

from PIL import Image


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def ffmpeg(*args, data=None):
    return subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error",
         "-filter_threads", "1", *args],
        input=data, stdout=subprocess.PIPE, check=True, timeout=60,
    ).stdout


def caption(text):
    """CEA-608 pop-on. Each byte has odd parity. Controls are sent twice."""
    def odd(byte):
        return byte if byte.bit_count() % 2 else byte | 128

    def pair(a, b):
        # ATSC user data with one field-one caption pair.
        return b"\x00\x00\x01\xb2GA94\x03\x41\xff\xfc" + bytes((odd(a), odd(b), 255))

    def control(code):
        return [pair(0x14, code)] * 2

    buf = text.encode("ascii")
    if len(buf) % 2:
        buf += b" "
    # Load the hidden memory, display it for three seconds, clear.
    return (control(0x20) + control(0x2E) + control(0x60)
            + [pair(a, b) for a, b in zip(buf[::2], buf[1::2])]
            + control(0x2F) + [b""] * 93 + control(0x2C))


def broadcast():
    """45 s of moving bars, one caption every 5 s, a 440 Hz test tone."""
    video = ffmpeg(
        "-f", "lavfi", "-i", "testsrc2=size=480x270:rate=30:duration=45",
        "-c:v", "mpeg2video", "-b:v", "1150k", "-bf", "0", "-g", "15",
        "-threads", "2", "-f", "mpeg2video", "pipe:1",
    )
    # An empty field two speaks first. Its two identical "resume caption
    # loading" codes made an automatic decoder miss all nine lines below.
    # A real receiver can tune in just here. The programme is in field one.
    resume_two = b"\x00\x00\x01\xb2GA94\x03\x41\xff\xfd\x94\x20\xff"
    captions = [resume_two, resume_two]
    for line in ("HELLO FROM THE TWELVE.", "THE BUS IS GREEN.", "HOW GREEN?",
                 "THE COLOUR OF A PEAR.", "WHAT ABOUT THE HAT?", "THAT IS A PEAR.",
                 "YES IT IS.", "LAST STOP.", "GO HOME NOW."):
        data = caption(">> " + line)
        captions.extend(data + [b""] * (150 - len(data)))
    del captions[-2:]  # remove two empty frames from the tail
    # Insert just before slice one of each picture. No B frames, so the
    # order here is also the order in which the viewer sees the words.
    slices = re.finditer(b"\x00\x00\x01\x01", video)
    parts = []
    start = 0
    for mark, cc in zip(slices, captions, strict=True):
        parts.extend([video[start:mark.start()], cc])
        start = mark.start()
    parts.append(video[start:])
    # Twenty-one seconds in, a picture that claims to have no size. One like it
    # ended the caption reader for good, and it said it had finished.
    picture = b"".join(parts)
    heads = [m.end() for m in re.finditer(b"\x00\x00\x01\xb3", picture)]
    hurt = heads[len(heads) * 21 // 45]
    picture = picture[:hurt] + bytes(3) + picture[hurt + 3:]
    stream = ffmpeg(
        "-f", "mpegvideo", "-fflags", "+genpts", "-r", "30", "-i", "pipe:0",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=45",
        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "ac3",
        "-muxrate", "2400000", "-f", "mpegts", "pipe:1", data=picture,
    )
    # Thirteen seconds in, a second and a half with no signal at all. ffmpeg 9
    # stopped there for good, and the set couldn't be switched off.
    half = len(stream) // 188 // 90 * 188
    return stream[:half * 26] + stream[half * 29:]


def listings():
    """Small examples of just the guide records this reader uses.

    VCT names the channel, MGT gives the EIT packet id, EIT supplies the
    listing. The reader ignores CRCs and continuity counters. This fragment
    is for its guide endpoint alone, never fed to a hardware decoder.
    """
    def packet(pid, table, seq=0):
        data = bytes((71, 64 + (pid >> 8), pid & 255, 16 + seq, 0)) + table
        return data.ljust(188, b"\xff")

    def section(kind, body):
        size = len(body) + 4
        return bytes((kind, 240 + (size >> 8), size & 255)) + body + bytes(4)

    name = "TST12".ljust(7, "\0").encode("utf-16-be")
    channel = name + bytes((240, 48, 1)) + bytes(11) + b"\x00\x09" + bytes(2)
    vct = section(0xC8, bytes((0, 1, 193, 0, 0, 0, 1)) + channel + bytes(2))
    mgt = section(0xC7, bytes((0, 1, 193, 0, 0, 0, 0, 1, 1, 0, 0xE1, 0xD0)) + bytes(7))
    title = b"A Pocket of Rain"
    words = b"\x01eng\x01\x00\x00" + bytes((len(title),)) + title
    start = int(time.time()) // 60 * 60 - 60 - 315964800 + 18
    event = start.to_bytes(4, "big") + (1800).to_bytes(3, "big") + bytes((len(words),))
    eit = section(0xCB, bytes((0, 9, 193, 0, 0, 0, 1, 192, 2)) + event + words + bytes(2))
    return (packet(0x1FFB, vct) + packet(0x1FFB, mgt, 1) + packet(0x1D0, eit)) * 3


class Receiver(http.server.BaseHTTPRequestHandler):
    """Loopback only. Accept the box's two HTTP ports on one ephemeral port.

    urllib uses http_proxy in the test processes. No request is forwarded.
    """
    def log_message(self, *args):
        pass

    def do_GET(self):
        url = urlsplit(self.path)
        if url.hostname != "box.invalid":
            return self.send_error(404)
        if url.path == "/auto/v12.1":
            self.server.tunes += 1
            self.send_response(200)
            self.send_header("Content-Type", "video/mp2t")
            self.end_headers()
            try:
                for _ in range(3):
                    for i in range(0, len(self.server.stream), 65536):
                        self.wfile.write(self.server.stream[i:i + 65536])
                        if self.server.done.wait(.15):
                            return
            except (BrokenPipeError, ConnectionResetError):
                pass
            return
        if url.path == "/auto/ch211000000":
            data, kind = listings(), "video/mp2t"
        else:
            records = {
                "/lineup.json": [{"GuideName": "TST12", "GuideNumber": "12.1",
                                  "Frequency": 211000000, "Modulation": "8vsb"}],
                "/discover.json": {"TunerCount": 2},
                "/status.json": [{"Frequency": 211000000} if self.server.busy else {}, {}],
            }
            if url.path not in records:
                return self.send_error(404)
            data, kind = json.dumps(records[url.path]).encode(), "application/json"
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def wait_for(read, description, seconds=35):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            if value := read():
                return value
        except (FileNotFoundError, BlockingIOError, json.JSONDecodeError):
            pass
        time.sleep(.2)
    raise TimeoutError(description)


def trial(home, box):
    settings = home / "settings.json"
    with http.server.HTTPServer(("127.0.0.1", 0), None) as spare:
        port = spare.server_port
    settings.write_text(json.dumps({"box": "box.invalid", "page": port}), encoding="utf-8")
    env = {
        "HOME": str(home), "TV_HOME": str(home), "TV_SETTINGS": str(settings),
        "http_proxy": f"http://127.0.0.1:{box.server_port}",
        "PATH": os.environ["PATH"], "PYTHONUTF8": "1", "PYTHONNOUSERSITE": "1",
        "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
    }

    def call(*args, viewer="joan", refuse=False):
        p = subprocess.run(
            [sys.executable, "-c", "from one_ear_up import tv; tv()", *args],
            cwd=home, env=dict(env, TV_AS=viewer),
            capture_output=True, text=True, encoding="utf-8", timeout=50,
        )
        check((p.returncode != 0) == refuse, f"tv {args!r} returned {p.returncode}: {p.stdout} {p.stderr}")
        return p.stdout.strip()

    def current():
        return json.loads((home / "now.json").read_text())

    def picture(path):
        with Image.open(path) as image:
            image.load()
            check(image.width > 0 and image.height > 0, "Empty picture")

    here = f"http://127.0.0.1:{port}"
    local = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def page(path, origin=here, **body):
        ask = urllib.request.Request(f"{here}/{path}", json.dumps(body).encode() if body else None,
                                     {"Content-Type": "application/json", "Origin": origin})
        try:
            with local.open(ask, timeout=20) as answer:
                return json.load(answer)
        except urllib.error.HTTPError as e:
            return e.code

    screen = subprocess.Popen([sys.executable, "-c", "from one_ear_up import page; page()"],
                              cwd=home, env=env, stdout=subprocess.DEVNULL)
    try:
        subprocess.run([sys.executable, "-c", "from one_ear_up import guide; guide()"],
                       cwd=home, env=env, timeout=20, check=True)
        check("A Pocket of Rain" in call("guide"), "The guide lost the programme")
        box.busy = True
        refusal = call("on", "12.1", refuse=True)
        check(box.tunes == 0 and "aerial" in refusal, "Did not leave the last tuner free")
        box.busy = False
        call("on", "pocket")
        show = home / "shows" / current()["show"]
        print("Guide, last tuner and tuning by title passed.", flush=True)
        wait_for(lambda: "BUS IS GREEN" in (show / "lines.jsonl").read_text().upper(),
                 "No closed caption arrived")
        check("bus is green" in call().lower(), "First viewer missed the bus")
        call("say", "The green bus.")
        reply = call(viewer="alex")
        check("bus is green" in reply.lower() and "The green bus." in reply, "Second viewer missed a line")
        check("alex" in call("off", refuse=True).lower(), "Failed to protect the other viewer")
        picture(call("look"))
        picture(json.loads(call("frame", "0:04"))["image"])
        with wave.open(call("hear", "0:01", "3").split("   ")[0], "rb") as wav:
            check(abs(wav.getnframes() / wav.getframerate() - 3) < .05, "Wrong sound duration")
        light = json.loads(call("light"))
        check(light.get("station") == "12.1" and light.get("light"), "No light from the set")
        print("Captions, two viewers, shared margin, pictures, audio and light passed.", flush=True)
        check([s[0] for s in page("now")["seats"]] == ["alex", "joan"], "Looking at the page took a seat")
        check(page("say", origin="http://elsewhere.invalid", who="pat", text="No.") == 403, "Another site got in")
        check("wrong" in page("now", who="Joan"), "The page took somebody's place")
        check("pat" in [s[0] for s in page("now", who="Pat")["seats"]], "No seat at the page")
        check("wrong" not in page("say", who="Pat", text="Is that a pear?"), "Couldn't speak from the page")
        check("Is that a pear?" in call(viewer="alex"), "Nobody heard the page")
        check("TV_AS" in call(viewer="pat", refuse=True), "A viewer sat down on somebody at the page")
        check("anyway" in call("off", refuse=True), "Pat's own agent wasn't told how")
        page("leave", who="Pat")
        check("pat" not in [s[0] for s in page("now")["seats"]], "The page didn't get up")
        print("Somebody at the page sat down, was heard, and got up.", flush=True)
        wait_for(lambda: "LAST STOP" in (show / "lines.jsonl").read_text().upper(),
                 "The captions never came back after a damaged picture")
        said = [json.loads(x) for x in (show / "lines.jsonl").read_text().splitlines()]
        at = {x["text"].upper(): x["t"] for x in said if x["kind"] == "said"}
        gap = next(t for x, t in at.items() if "LAST STOP" in x) - next(t for x, t in at.items() if "BUS IS GREEN" in x)
        check(abs(gap - 30) < 1, f"The captions came back {gap - 30:+.1f} seconds out of step")
        print("A damaged picture, and the captions came back in time.", flush=True)
        call("leave", viewer="alex")
        call("off")
        wait_for(lambda: current().get("on") is False, "Recorder did not switch off")
        check(box.tunes == 1, "Expected just one stream")
    finally:
        screen.terminate()
        screen.wait(timeout=5)
        # Also let the recorder finish if a check fails in mid-show.
        if (home / "ask").is_dir():
            stop = home / "ask/off.json"
            tmp = stop.with_suffix(".tmp")
            tmp.write_text(json.dumps({"at": time.time(), "who": "joan"}))
            tmp.replace(stop)
        if (home / "set.lock").exists():
            with (home / "set.lock").open() as lock:
                wait_for(lambda: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB) or True,
                         "Recorder still held the lock")
    left = [str(p.relative_to(home)) for p in home.rglob("*.wav")]
    check(not left, f"The sound was to go when the set did, and there's still {left}")
    print("Both viewers finished, the recorder released the tuner, and none of the sound is left.")


def main():
    for tool in ["ffmpeg", "ffprobe"]:
        check(shutil.which(tool), f"Install {tool} first")
    with tempfile.TemporaryDirectory(prefix="test-card-") as tmp:
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Receiver) as box:
            box.stream = broadcast()
            box.busy = False
            box.tunes = 0
            box.done = threading.Event()
            thread = threading.Thread(target=box.serve_forever, daemon=True)
            thread.start()
            try:
                trial(Path(tmp).resolve(), box)
            except Exception:
                log = Path(tmp) / "set.log"
                if log.exists():
                    print(log.read_text(errors="replace")[-1200:], file=sys.stderr)
                raise
            finally:
                box.done.set()
                box.shutdown()
                thread.join()


if __name__ == "__main__":
    main()
