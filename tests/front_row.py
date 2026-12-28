"""Try the installed projector with one terminal and one page, in an empty home.
Run with python tests/front_row.py. No tuner, film, model or internet needed.
"""
import io
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

from PIL import Image, ImageChops


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def trial(home):
    env = {**os.environ, "TV_HOME": str(home), "TV_AS": "joan", "TV_SETTINGS": str(home / "settings.json")}
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    local = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def request(path, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(url + path, data, {"Content-Type": "application/json", "Origin": url})
        with local.open(req, timeout=5) as response:
            return response.read()

    def visit(path="/now", body=None):
        return json.loads(request(path, body))

    def wait_for(what):
        for _ in range(80):
            data = visit("/now", seat)
            check("wrong" not in data, data.get("wrong"))
            if what(data):
                return data
            time.sleep(.15)
        raise AssertionError(f"Still waiting for the page at scene {data['scene']}")

    def command(tool, *args, refuse=False, as_="joan"):
        proc = subprocess.run([sys.executable, "-c", f"from one_ear_up import {tool}; {tool}()", *args],
                              env={**env, "TV_AS": as_}, cwd=home, capture_output=True, text=True, timeout=16)
        check((proc.returncode != 0) == refuse, (proc.stdout, proc.stderr))
        return proc.stdout + proc.stderr

    with (home / "log").open("w") as log:
        film = subprocess.Popen([sys.executable, "-u", "-c", "from one_ear_up import projector; projector()",
                                 "--demo", "--view", str(port), "--hold", "2.5", "--wait", "60"],
                                env=env, cwd=home, stdout=log, stderr=subprocess.STDOUT)
    try:
        for _ in range(80):
            if url in (home / "log").read_text() or film.poll() is not None:
                break
            time.sleep(.1)
        check(url in (home / "log").read_text(), (home / "log").read_text())
        run = visit()["run"]
        check("nobody yet" in command("front_row", "who", as_="early"), "Somebody's in an empty row")
        first = command("front_row", "next", as_="early")
        check("You're in the row" in first and "holding for somebody else" in first, "Sat down and wasn't told: " + first)
        check("you" in command("front_row", "who", as_="early"), "Sat down and isn't in the row")
        early = home / "front-row" / "seats" / "early.json"; early.write_text(json.dumps({**json.loads(early.read_text()), "left": True}))
        check(b'Sit down' in request("/") and "lamp" in visit("/shapes"), "Missing page or shape picker")
        seats = home / "front-row" / "seats"
        check([p.name for p in seats.glob("*.json")] == ["early.json"], "Looking took a seat")
        seat = dict(run=run, who="Lee", ticket=secrets.token_hex(16), shape="lamp")
        check("wrong" not in visit("/sit", seat), "Couldn't sit down")
        check("wrong" in visit("/sit", dict(seat, ticket=secrets.token_hex(16))), "Two tabs took one name")
        check("TV_AS" in command("front_row", "next", as_="lee", refuse=True), "Page lost its name")
        check("already" in command("projector", "--demo", "--view", "0", refuse=True), "Second projector started")
        check("wrong" not in visit("/start", seat), "Couldn't start it alone")
        command("front_row", "as", "hat")
        for i in range(1, 5):
            data = wait_for(lambda d: d["scene"] == i)
            with Image.open(io.BytesIO(request("/view.jpg"))) as still:
                still.verify()
            if i == 1:
                check("wrong" not in visit("/say", dict(seat, scene=i, text="@Joan All aboard.")), "Couldn't speak")
            output = command("front_row", "next")
            check(data["seen"] in output, "Terminal and page saw different scenes: " + output)
            check("you (hat)" in output and "Lee (lamp)" in output, "Not told who's in the row, themselves as well: " + output)
            # An omitted reels map can put the last frame on the first contact sheet.
            image = output.split("if you want one: ")[1].splitlines()[0]
            source = home / "front-row" / "shows" / "demo-twelve" / "pic" / f"{i-1:05d}.jpg"
            with Image.open(image) as sheet, Image.open(source) as expected:
                expected.thumbnail((440, 248))
                area = sheet.crop((12, 12, 12+expected.width, 12+expected.height))
                diff = ImageChops.difference(area, expected).convert("L").resize((1, 1)).getpixel((0, 0))
                check(diff < 12, f"Wrong contact sheet at scene {i}")
            if i == 1:
                check("@Joan All aboard." in output, "Missing remark from the page")
                command("front_row", "say", "After you.")
                audience = wait_for(lambda d: ["joan", "After you."] in d["remarks"])
                check({q[1] for q in audience["seats"]} == {"lamp", "hat"}, "Missing silhouette")
                check("wrong" in visit("/sit", dict(seat, who="Joan")), "Terminal lost its name")
            if i == 2:
                late = visit("/say", dict(seat, scene=1, text="Too late."))
                check("wrong" in late, "Spoke on the wrong scene")
            print(f"Scene {i} reached both seats with the right picture.", flush=True)
        visit("/leave", seat)
        check(json.loads((seats / "lee.json").read_text())["left"], "Page stayed seated")
        check(film.wait(timeout=16) == 0, "Projector failed")
        keepsake = command("keepsake", "The Twelve", "Test")
        check(keepsake.count("<section>") == 4 and keepsake.count("class=r>") == 2, "Wrong keepsake")
        print("Both remarks kept. Lights up.")
    finally:
        if film.poll() is None:
            film.terminate()
            film.wait(timeout=5)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        trial(Path(work).resolve())
