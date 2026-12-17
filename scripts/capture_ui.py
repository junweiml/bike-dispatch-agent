"""用无头 Edge 截取控制台页面，供报告与答辩 PPT 使用。"""

from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "ui"
DB = ROOT / "output" / "ui_demo.db"
PORT = 8765
BASE = f"http://127.0.0.1:{PORT}"


def wait_server(timeout: float = 30.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{BASE}/api/health", timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.4)
    raise RuntimeError("服务启动超时")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    if DB.exists():
        DB.unlink()
    env = dict(os.environ, PYTHONPATH=str(ROOT), BIKE_DB_PATH=str(DB))
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.api.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=str(ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        wait_server()
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 960}, device_scale_factor=2)
            page.goto(BASE + "/", wait_until="networkidle")
            page.wait_for_selector("#mapBox svg")
            page.wait_for_selector("#stationBody tr")
            page.wait_for_timeout(400)
            page.screenshot(path=str(OUT / "console_before.png"), full_page=True)
            page.screenshot(path=str(OUT / "console_before_view.png"))

            page.click("#btnRun")
            page.wait_for_function("document.querySelector('#planSub').textContent.includes('方案 #')")
            page.wait_for_function("document.querySelector('#taskBody').textContent.includes('放车') || document.querySelector('#taskBody').textContent.includes('取车')")
            page.wait_for_timeout(500)
            page.screenshot(path=str(OUT / "console_after.png"), full_page=True)
            page.screenshot(path=str(OUT / "console_after_view.png"))
            page.locator("#mapBox").screenshot(path=str(OUT / "map_route.png"))

            page.click("#tabData")
            page.wait_for_function("document.querySelector('#dOrders').textContent !== '-'")
            page.wait_for_timeout(300)
            page.screenshot(path=str(OUT / "data_view.png"), full_page=True)

            page.click("#tabConsole")
            page.click("#btnReset")
            page.wait_for_function("document.querySelector('#hint').textContent.includes('已重置')")
            page.check("#chkFail")
            page.click("#btnRun")
            page.wait_for_function("document.querySelector('#planSub').textContent.includes('方案 #')")
            page.wait_for_timeout(500)
            page.screenshot(path=str(OUT / "console_fallback.png"), full_page=True)
            browser.close()
        print("screenshots saved to", OUT)
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except Exception:
            server.kill()


if __name__ == "__main__":
    main()
