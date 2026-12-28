"""A browser uses the same seats and margin as the terminal. No seat until you ask for one."""
import fcntl
import http.server
import json
import re
import secrets
import time
from pathlib import Path

from files import called, line, load, save
import row


def shapes():
    # Use the silhouettes themselves as the keys on the seat picker.
    return {name: {"label": label,
                   "paths": [" ".join(f"{x:.1f},{y:.1f}" for x, y in poly)
                             for poly in row.outline(name)]}
            for name, label in row.SHAPES.items()}


def handler(home, folder, title, count, state, preview=None):
    page = Path(__file__).with_name("front-row.html").read_bytes()
    choices = json.dumps(shapes()).encode()
    run = secrets.token_hex(16)
    lock = state["lock"]
    seats = Path(home, "seats")
    margin = Path(folder, "margin.jsonl")

    def snapshot():
        # The frame, dialogue and remarks are published together, after painting.
        with lock:
            return dict(title=title, of=count, run=run, ended=state.get("ended", False), alone=round(state.get("alone", 0)),
                        **state.get("screen", {"scene": 0, "n": "waiting", "preview": bool(preview)}))

    def action(path, data):
        """One tab holds one name. A delayed request cannot evict a terminal or a new sitting."""
        if data.get("run") != run or state.get("ended"):
            return "The lights are up. Reload for a new sitting."
        who, ticket = data.get("who"), data.get("ticket")
        if not isinstance(who, str) or not any(c.isalnum() for c in who):
            return "Put a name in first."
        who = called(who)
        if not isinstance(ticket, str) or not re.fullmatch("[0-9a-f]{32}", ticket):
            return "Reload the page to take a seat."
        seat = seats / (who + ".json")
        x = load(seat, {}) or {}
        mine = x.get("page") == ticket
        active = not x.get("left") and time.time() - x.get("when", 0) < 60
        if path == "/leave":
            if mine:
                save(str(seat), {**x, "left": True})
            return
        if active and not mine:
            return f"Somebody's already here as {who}. Pick another name."
        if path == "/sit":
            shape = data.get("shape")
            if not isinstance(shape, str) or shape not in row.SHAPES:
                return "Pick a shape for the front row."
            x = {"show": Path(folder).name, "page": ticket, "shape": shape, "n": 0, "notes": []}
        elif not mine or x.get("left"):
            return "Take a seat first."
        if path == "/start":
            state["go"] = True
        scene = state.get("screen", {}).get("scene", 0)
        if path == "/say":
            words = data.get("text")
            if not isinstance(words, str) or not (words := line(words)[:600]):
                return "Say something first."
            if not scene or data.get("scene") != scene or scene != state["i"] + 1:
                return "The scene just changed. Press Enter to say it here."
            note = dict(who=who, t=state["scene"][-1]["t"], at=time.time(), text=words)
            with margin.open("a", encoding="utf-8") as out:
                fcntl.flock(out, fcntl.LOCK_EX)
                out.write(json.dumps(note) + "\n")
                out.flush()
        t = state["scene"][-1]["t"] if scene and scene == state["i"] + 1 else x.get("t", 0)
        if path != "/now" or x["t"] != t or time.time() - x["when"] > 5:
            save(str(seat), {**x, "t": t, "when": time.time()})

    class Back(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, data, kind="application/json", status=200):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def ours(self):
            port = self.server.server_port
            return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

        def do_GET(self):
            if not self.ours():
                return self.send_error(403)
            path = self.path.partition("?")[0]
            if path == "/":
                return self.send(page, "text/html; charset=utf-8")
            if path == "/shapes":
                return self.send(choices)
            if path == "/now":
                return self.send(json.dumps(snapshot()).encode())
            if path == "/view.jpg":
                with lock:
                    image = state.get("image", preview)
                if image:
                    return self.send(Path(image).read_bytes(), "image/jpeg")
            return self.send_error(404)

        def do_POST(self):
            if self.path not in ("/sit", "/now", "/say", "/start", "/leave"):
                return self.send_error(404)
            size = self.headers.get("Content-Length", "")
            if (not self.ours() or self.headers.get("Origin") != "http://" + self.headers["Host"]
                    or self.headers.get_content_type() != "application/json"
                    or not re.fullmatch("[0-9]{1,4}", size) or not 0 < int(size) <= 9000):
                return self.send_error(403)
            try:
                data = json.loads(self.rfile.read(int(size)))
                if not isinstance(data, dict):
                    raise ValueError
            except (ValueError, RecursionError):
                return self.send_error(400)
            with lock:
                # Don't invite a second Enter while the old frame is still the only one
                # the page can see. The submitted line stays in its box in the meantime.
                if self.path == "/say":
                    lock.wait_for(lambda: state.get("screen", {}).get("scene", 0) == state["i"] + 1, timeout=2)
                wrong = action(self.path, data)
                out = snapshot()
            if wrong:
                out["wrong"] = wrong
            elif self.path == "/sit":
                out["name"] = row.nice(called(data["who"]))
            return self.send(json.dumps(out).encode())

    return Back
