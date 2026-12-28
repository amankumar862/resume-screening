"""Demo mode: `python demo.py serve` opens the app on sample data, `python demo.py record` films a tour."""

import asyncio
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
API_PORT, WEB_PORT = "5001", "5174"
SITE = f"http://localhost:{WEB_PORT}"

# Set before anything imports Config, which switches to sample data and offline scoring in demo mode.
os.environ.update({
    "DEMO_MODE": "true", "API_PORT": API_PORT, "WEB_PORT": WEB_PORT, "API_TARGET": f"http://127.0.0.1:{API_PORT}",
    "FLASK_ENV": "production",
})
sys.path.insert(0, str(BACKEND))


def wait_for(url: str, process: subprocess.Popen) -> None:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(240):
        if process.poll() is not None:
            raise SystemExit(f"A server stopped before {url} was ready. Is another demo already running?")
        try:
            opener.open(url, timeout=2)
            return
        except OSError:
            time.sleep(0.5)
    raise SystemExit(f"{url} did not start")


def start_servers() -> list[subprocess.Popen]:
    log = open(BACKEND / "demo_data" / "servers.log", "w", encoding="utf-8")
    api = subprocess.Popen([sys.executable, "app.py"], cwd=BACKEND, stdout=log, stderr=log)
    web = subprocess.Popen(
        ["node", "node_modules/vite/bin/vite.js", "--strictPort"], cwd=ROOT / "frontend", stdout=log, stderr=log
    )
    processes = [api, web]
    try:
        wait_for(f"http://127.0.0.1:{API_PORT}/health", api)
        wait_for(SITE, web)
    except BaseException:
        stop(processes)
        raise
    return processes


def stop(processes) -> None:
    for process in processes:
        if sys.platform == "win32":  # a virtual environment's python.exe starts a second process
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)
        else:
            process.terminate()


OVERLAY = """
(() => {
  if (window.top !== window) return;
  addEventListener('DOMContentLoaded', () => {
    const cursor = document.createElement('div');
    cursor.innerHTML = '<svg width="26" height="26" viewBox="0 0 24 24"><path d="M5 2l14 11-6.4.9L9.3 20z" fill="#fff" stroke="#10242c" stroke-width="1.5" stroke-linejoin="round"/></svg>';
    cursor.style.cssText = 'position:fixed;left:0;top:0;z-index:2147483647;pointer-events:none;filter:drop-shadow(0 2px 5px rgba(0,0,0,.5));transform:translate(' + (sessionStorage.cx || 800) + 'px,' + (sessionStorage.cy || 450) + 'px)';
    const caption = document.createElement('div');
    caption.id = 'tour-caption';
    caption.style.cssText = 'position:fixed;left:50%;bottom:34px;translate:-50% 0;z-index:2147483646;pointer-events:none;padding:13px 26px;border-radius:999px;background:rgba(7,21,27,.9);color:#fff;font:560 21px "Instrument Sans Variable",sans-serif;box-shadow:0 14px 44px rgba(0,0,0,.45);border:1px solid rgba(242,200,132,.55);transition:opacity .35s;white-space:nowrap';
    caption.textContent = sessionStorage.caption || '';
    caption.style.opacity = sessionStorage.caption ? 1 : 0;
    // A modal dialog covers everything outside it, so the overlay moves into the open dialog.
    const host = () => document.querySelector('dialog[open]') || document.body;
    const attach = () => { const h = host(); if (cursor.parentNode !== h) h.append(caption, cursor); };
    attach();
    new MutationObserver(attach).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['open'] });
    addEventListener('mousemove', (e) => {
      sessionStorage.cx = e.clientX; sessionStorage.cy = e.clientY;
      cursor.style.transform = `translate(${e.clientX}px,${e.clientY}px)`;
    }, true);
    addEventListener('mousedown', () => cursor.animate([{ scale: 1 }, { scale: 0.78 }, { scale: 1 }], 260), true);
    window.tourCaption = (text) => { sessionStorage.caption = text; caption.textContent = text || caption.textContent; caption.style.opacity = text ? 1 : 0; };
  });
})();
"""


class Recorder:
    """Pipes the browser's own frames into ffmpeg at a steady 30 fps. Only the page is captured, never the desktop."""

    FPS = 30

    def __init__(self, session, output: Path):
        import imageio_ffmpeg

        self.session, self.latest, self.received, self.running = session, None, 0, True
        self.encoder = subprocess.Popen(
            [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(self.FPS),
             "-c:v", "mjpeg", "-i", "-", "-vf", "scale=1920:1080:flags=lanczos:in_range=pc:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast",
             "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output)],
            stdin=subprocess.PIPE,
        )
        self.thread = threading.Thread(target=self._write)

    async def start(self):
        import base64

        def on_frame(event):
            self.latest = base64.b64decode(event["data"])
            self.received += 1
            asyncio.ensure_future(self.session.send("Page.screencastFrameAck", {"sessionId": event["sessionId"]}))

        self.session.on("Page.screencastFrame", on_frame)
        await self.session.send("Page.startScreencast", {"format": "jpeg", "quality": 93, "maxWidth": 1920, "maxHeight": 1080})
        while self.latest is None:
            await asyncio.sleep(0.05)
        self.began = time.perf_counter()
        self.thread.start()

    def _write(self):
        written = 0
        while self.running:
            due = int((time.perf_counter() - self.began) * self.FPS)
            while written < due:
                self.encoder.stdin.write(self.latest)
                written += 1
            time.sleep(0.004)

    async def finish(self) -> tuple[float, float]:
        seconds = time.perf_counter() - self.began
        self.running = False
        await asyncio.to_thread(self.thread.join)
        self.encoder.stdin.close()
        if await asyncio.to_thread(self.encoder.wait):
            raise SystemExit("The video could not be encoded")
        return seconds, self.received / seconds


async def tour(output: Path) -> None:
    from playwright.async_api import async_playwright

    still = "--still" in sys.argv  # for machines without a GPU
    async with async_playwright() as p:
        options = {"executable_path": os.environ["DEMO_CHROME"]} if os.environ.get("DEMO_CHROME") else {"channel": "chromium"}
        browser = await p.chromium.launch(
            args=["--force_high_performance_gpu", "--ignore-gpu-blocklist", "--no-proxy-server"], **options
        )
        context = await browser.new_context(viewport={"width": 1600, "height": 900}, device_scale_factor=1.2)
        if still:
            await context.add_init_script("try { localStorage.setItem('vs_motion', 'off') } catch {}")
        await context.add_init_script(OVERLAY)
        page = await context.new_page()
        page.set_default_timeout(20000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("dialog", lambda dialog: asyncio.ensure_future(dialog.accept()))
        at = [800.0, 450.0]

        async def pause(seconds):
            await page.wait_for_timeout(seconds * 1000)

        async def say(text):
            await page.evaluate("text => window.tourCaption(text)", text)

        async def glide(x, y, seconds=0.7):
            begin, start = time.perf_counter(), list(at)
            while (part := min(1.0, (time.perf_counter() - begin) / seconds)) < 1:
                eased = part * part * (3 - 2 * part)
                await page.mouse.move(start[0] + (x - start[0]) * eased, start[1] + (y - start[1]) * eased)
                await asyncio.sleep(0.012)
            await page.mouse.move(x, y)
            at[:] = [x, y]

        async def centre(locator):
            await locator.wait_for()
            await locator.scroll_into_view_if_needed()
            box = await locator.bounding_box()
            return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2

        async def click(target, after=0.9):
            locator = page.locator(target).first if isinstance(target, str) else target
            await glide(*await centre(locator))
            await pause(0.15)
            await glide(*await centre(locator), 0.05)  # the page may have settled while the cursor travelled
            await page.mouse.down()
            await page.mouse.up()
            await pause(after)

        async def drag(card, column):
            await glide(*await centre(card))
            await page.mouse.down()
            await pause(0.15)
            x, _ = await centre(column)
            await glide(x, at[1] + 30, 1.1)
            await pause(0.25)
            await page.mouse.up()
            await pause(1.1)

        async def sign_in(label):
            if await page.locator("[aria-label='Sign out']").count():
                await click("[aria-label='Sign out']", 0.6)
            await click(".topbar >> text=Sign in", 0.7)
            button = page.locator(f".demo-logins button:has-text('{label}')")
            await click(button, 1.2)
            if await button.count() and await button.is_enabled():
                await click(button, 1.2)
            await page.locator("[aria-label='Sign out']").wait_for()
            await pause(0.5)

        await page.goto(SITE)
        await page.wait_for_selector(".backdrop.is-ready")
        await pause(1.5)
        gpu = await page.evaluate(
            "(() => { const g = document.createElement('canvas').getContext('webgl2');"
            " const x = g.getExtension('WEBGL_debug_renderer_info'); return x && g.getParameter(x.UNMASKED_RENDERER_WEBGL) })()"
        )
        recorder = Recorder(await context.new_cdp_session(page), output)
        await recorder.start()
        try:
            await say("VeritasScreen: fair, explainable resume screening")
            await glide(1000, 380, 1.6)
            await pause(2.2)
            await say("Contact details are hidden before scoring")
            await click("text=Placement cell sees", 1.6)
            await click("text=Scorer sees", 1.9)

            await sign_in("Student")
            await say("Students see which jobs they qualify for")
            await pause(1.8)
            await click(".card:has-text('Cloud Engineer') button:has-text('Apply')", 0.4)
            await page.wait_for_selector("text=Application submitted")
            await pause(1.8)
            await say("Every application shows its status and score")
            await click("text=My applications", 2.6)

            await sign_in("Company")
            await say("Companies open a job and score everyone in one click")
            await click("h3:text-is('Backend Developer')", 1.8)
            await click("text=Evaluate Scores", 0.5)
            await page.wait_for_selector("text=Evaluation complete")
            await pause(2)
            await say("Each rank can be explained")
            await click(page.locator("tbody tr").first, 2.8)
            await click("[aria-label='Close student details']", 0.6)
            await say("Move candidates through the hiring board")
            await click("text=Hiring board", 1)
            columns = page.locator(".kanban-column")
            await drag(columns.nth(0).locator(".kanban-card").nth(0), columns.nth(1))
            await drag(columns.nth(0).locator(".kanban-card").nth(0), columns.nth(2))

            await sign_in("Faculty")
            await say("Faculty follow students semester by semester")
            await pause(1.6)
            await click("text=Sem 5", 1.8)

            await sign_in("Placement admin")
            await say("The team runs Scrum inside the app")
            await click("text=Agile workspace", 2)
            await drag(page.locator(".kanban-card:has-text('Burndown and velocity')"), columns.nth(3))
            await drag(page.locator(".kanban-card:has-text('Email students')"), columns.nth(1))
            await say("Product backlog with priorities and story points")
            await click(".segmented >> text=Backlog", 1.8)
            await click(".backlog-title >> nth=2", 2.2)
            await click("dialog [aria-label='Close']", 0.6)
            await say("Burndown and velocity update as work finishes")
            await click(".segmented >> text=Reports", 1.2)
            plot = await page.locator(".plot").first.bounding_box()
            await glide(plot["x"] + 60, plot["y"] + 110)
            await glide(plot["x"] + plot["width"] * 0.55, plot["y"] + 120, 1.8)
            await glide(*await centre(page.locator(".plot").nth(1)))
            await pause(1.4)
            await say("Daily standups show blockers")
            await click(".segmented >> text=Standup", 2.4)
            await say("Retrospective actions become backlog items")
            await click(".segmented >> text=Retrospective", 1.4)
            await click("text=Add to backlog", 1.8)
            await say("Dark or light")
            await click(".sidebar-drawer [aria-label='Switch to light theme']", 1.8)
            await click(".segmented >> text=Sprint board", 1.8)
            await click(".sidebar-drawer [aria-label='Switch to dark theme']", 1)
            await say("VeritasScreen, shown with invented sample data")
            await click(".sidebar-drawer .brand", 1)
            await glide(1150, 330, 1.4)
            await pause(3)
        finally:
            seconds, rate = await recorder.finish()  # keeps whatever was filmed if a step fails
        await browser.close()
        summary = f"Recorded {seconds:.0f}s at {rate:.0f} captured frames per second on {gpu}. Page errors: {errors or 'none'}"
        print(summary)
        output.with_suffix(".log").write_text(summary, encoding="utf-8")


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "serve"
    from scripts.demo_data import seed_demo

    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", int(API_PORT))) == 0:
            raise SystemExit("The demo is already running. Close its window first.")
    print("Creating sample data...")
    seed_demo()
    from providers.db_provider import reset_engine

    reset_engine()
    processes = start_servers()
    try:
        if mode == "record":
            print("Filming the tour. This takes about two minutes and runs out of sight.")
            try:
                asyncio.run(tour(ROOT / "demo-video.mp4"))
            except Exception as error:
                (ROOT / "demo-video.log").write_text(f"The tour stopped early: {error}", encoding="utf-8")
                raise
        else:
            print(f"Demo is running at {SITE}. Close this window or press Ctrl+C to stop.")
            webbrowser.open(SITE)
            processes[0].wait()
    except KeyboardInterrupt:
        pass
    finally:
        stop(processes)


if __name__ == "__main__":
    main()
