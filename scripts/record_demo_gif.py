"""Record the demo GIF: drive the real UI in headless Chrome (CDP), save frames, make a GIF.

Dev helper, not part of the app. Needs Chrome/Chromium, ffmpeg and a running stack (make up).
Run with:
    uv run --no-project --with websocket-client==1.8.0 python -I scripts/record_demo_gif.py \
        http://localhost:8501 "<question>" docs/assets/demo.gif /tmp/gifwork [--dry-run]
--dry-run types the question but never clicks Research (no LLM calls, no quota used).
"""

import base64
import json
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import websocket

ui_url, question, out_gif, work = sys.argv[1], sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4])
dry_run = "--dry-run" in sys.argv
PORT = 9335
FRAME_EVERY_S = 3.0
MAX_RUN_S = 20 * 60
MAIN = "(document.querySelector('[data-testid=\"stMain\"]') || document.scrollingElement)"

frames = work / "frames"
shutil.rmtree(frames, ignore_errors=True)
frames.mkdir(parents=True)
count = 0

chrome = shutil.which("google-chrome") or shutil.which("chromium")
proc = subprocess.Popen(
    [
        chrome,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--hide-scrollbars",
        f"--remote-debugging-port={PORT}",
        f"--remote-allow-origins=http://127.0.0.1:{PORT}",
        f"--user-data-dir={work / 'chrome'}",
        "--window-size=1280,860",
        "about:blank",
    ],
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
)


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), msg, flush=True)


try:
    for _ in range(50):
        try:
            tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json"))
            break
        except OSError:
            time.sleep(0.2)
    tab = next(t for t in tabs if t["type"] == "page")
    ws = websocket.create_connection(tab["webSocketDebuggerUrl"], origin=f"http://127.0.0.1:{PORT}")
    msg_id = 0

    def call(method: str, **params):
        global msg_id
        msg_id += 1
        ws.send(json.dumps({"id": msg_id, "method": method, "params": params}))
        while True:
            m = json.loads(ws.recv())
            if m.get("id") == msg_id:
                return m.get("result", {})

    def js(expr: str):
        return (
            call("Runtime.evaluate", expression=expr, returnByValue=True)
            .get("result", {})
            .get("value")
        )

    def frame(copies: int = 1) -> None:
        global count
        data = base64.b64decode(call("Page.captureScreenshot", format="png")["data"])
        for _ in range(copies):
            count += 1
            (frames / f"{count:05d}.png").write_bytes(data)

    def scroll_to(y: str) -> None:
        js(f"(() => {{ const m = {MAIN}; m.scrollTop = {y}; }})()")

    call("Page.enable")
    call(
        "Emulation.setDeviceMetricsOverride",
        width=1280,
        height=860,
        deviceScaleFactor=1,
        mobile=False,
    )
    call("Page.navigate", url=ui_url)
    for _ in range(60):
        if js("!!document.querySelector('textarea')"):
            break
        time.sleep(0.5)
    else:
        raise SystemExit("the question box never appeared")
    time.sleep(1.5)
    frame(copies=10)

    js("document.querySelector('textarea').focus()")
    for i in range(0, len(question), 3):
        call("Input.insertText", text=question[i : i + 3])
        frame()
    frame(copies=8)

    box = js("""(() => { const b = [...document.querySelectorAll('button')]
        .find(x => x.innerText.trim() === 'Research'); if (!b) return null;
        const r = b.getBoundingClientRect();
        return [r.x + r.width / 2, r.y + r.height / 2]; })()""")
    if not box:
        raise SystemExit("Research button not found")
    if dry_run:
        log("dry run: not clicking Research")
    else:
        x, y = box
        for kind in ("mousePressed", "mouseReleased"):
            call("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left", clickCount=1)
        log("clicked Research")
        start = time.time()
        while time.time() - start < MAX_RUN_S:
            time.sleep(FRAME_EVERY_S)
            scroll_to("m.scrollHeight")
            frame()
            state = js("""(() => { const t = document.body.innerText;
                if ([...document.querySelectorAll('button')]
                    .some(b => b.innerText.includes('Download Markdown'))) return 'done';
                if (document.querySelector('[data-testid="stAlertContentError"]')) return 'error';
                return 'running'; })()""")
            if count % 20 == 0:
                log(f"{count} frames, {int(time.time() - start)} s, state={state}")
            if state != "running":
                log(f"finished: {state} after {int(time.time() - start)} s")
                break
        else:
            log("gave up: run took longer than the limit")
        time.sleep(2)
        # Show the result: the metrics row and the report, scrolling down slowly.
        js("""(() => { const s = [...document.querySelectorAll('summary')]
            .find(x => x.innerText.includes("Agents' progress"));
            if (s && s.parentElement.open) s.click(); })()""")
        time.sleep(1)
        scroll_to("0")
        time.sleep(0.5)
        frame(copies=20)
        height = js(f"{MAIN}.scrollHeight") or 0
        y = 0
        while y < height - 860:
            y += 120
            scroll_to(str(y))
            time.sleep(0.15)
            frame(copies=2)
        frame(copies=25)
finally:
    proc.terminate()

log(f"{count} frames captured; making the GIF")
palette = work / "palette.png"
src = ["-framerate", "10", "-i", str(frames / "%05d.png")]
scale = "scale=960:-1:flags=lanczos"
subprocess.run(
    [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        *src,
        "-vf",
        f"{scale},palettegen=max_colors=128",
        str(palette),
    ],
    check=True,
)
subprocess.run(
    [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        *src,
        "-i",
        str(palette),
        "-lavfi",
        f"{scale}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=5",
        str(out_gif),
    ],
    check=True,
)
log(f"saved {out_gif} ({out_gif.stat().st_size / 1e6:.1f} MB, {count / 10:.0f} s)")
