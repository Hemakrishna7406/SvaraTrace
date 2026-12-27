"""Optional real-browser regression; fixture-only, no provider access.
Run from repo: python frontend-build/browser_smoke.py
Requires Playwright and a Chromium executable (SVARATRACE_TEST_CHROMIUM optional).
"""
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parent.parent
with tempfile.TemporaryDirectory() as tempdir:
    os_env = {**os.environ, "SARVAM_API_KEY": "", "SARVAM_VOICE_AGENTS_API_KEY": "",
        "SVARATRACE_LIVE_ENABLED": "false", "SVARATRACE_PRO_ENABLED": "false",
        "SVARATRACE_ANALYSIS_ENABLED": "false", "SVARATRACE_TRANSLATION_ENABLED": "false",
        "SVARATRACE_PRISM_ENABLED": "false", "SVARATRACE_DICTATE_ENABLED": "false",
        "SVARATRACE_DOCUMENT_ENABLED": "false", "SVARATRACE_VOICE_AGENT_IMPORT_ENABLED": "false",
        "SVARATRACE_PASSWORD": "fixture-test-password", "SVARATRACE_PASSWORD_HASH": "",
        "SVARATRACE_PUBLIC_ORIGIN": "", "SVARATRACE_COOKIE_SECURE": "false",
        "SVARATRACE_HISTORY_PATH": str(Path(tempdir) / "history.sqlite3")}
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.main:app", "--host","127.0.0.1","--port",str(port)], cwd=root, env=os_env)
    try:
        for _ in range(80):
            try:
                urllib.request.urlopen(base + "/api/health", timeout=1).close(); break
            except OSError:
                if server.poll() is not None: raise RuntimeError("Fixture server exited")
                time.sleep(.1)
        else: raise RuntimeError("Fixture server did not respond")
        with sync_playwright() as pw:
            executable = os.getenv("SVARATRACE_TEST_CHROMIUM")
            launch = {"headless": True, "args": ["--no-sandbox","--disable-dev-shm-usage"]}
            if executable: launch["executable_path"] = executable
            browser = pw.chromium.launch(**launch)
            page = browser.new_page(viewport={"width":1440,"height":900})
            errors=[]; page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(base, wait_until="networkidle")
            page.locator("#hero-open.boardui-control").wait_for()
            page.locator("#specimen-next").click()
            expect(page.locator("#specimen-position")).to_have_text("Stage 2 of 3")
            page.locator("#theme-toggle").click()
            assert page.locator("html").get_attribute("data-theme") == "dark"
            page.locator("#theme-toggle").click()
            assert page.locator("html").get_attribute("data-theme") == "light"
            out = os.getenv("SVARATRACE_SCREENSHOTS")
            def shot(name):
                if out:
                    Path(out).mkdir(parents=True, exist_ok=True)
                    page.screenshot(path=str(Path(out)/name))
            shot("overview-light.png")
            page.locator("#hero-open").click()
            page.locator("#workspace-password").wait_for()
            page.locator("#workspace-password").fill("fixture-test-password")
            shot("signin-light.png")
            page.locator("#signin-submit.boardui-control").click()
            page.locator("#case-list li").first.wait_for()
            page.locator("#run-button.boardui-control").click()
            page.locator("#export-button:not([disabled])").wait_for()
            assert page.locator("#advisory-section").is_hidden()
            assert page.locator("#run-button").inner_text().strip().endswith("Run evaluation")
            page.locator("#theme-toggle").click()
            assert page.locator("html").get_attribute("data-theme") == "dark"
            shot("workspace-dark.png")
            page.set_viewport_size({"width":390,"height":844})
            page.wait_for_timeout(150)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "unexpected horizontal viewport overflow"
            shot("workspace-mobile-dark.png")
            page.locator("#theme-toggle").click()
            assert page.locator("html").get_attribute("data-theme") == "light"
            page.locator("#signout-button").click()
            page.locator("#hero-open").wait_for()
            assert page.locator("#signout-button").is_hidden()
            page.locator("#hero-open").click()
            page.locator("#workspace-password").wait_for()
            assert not errors, errors
            browser.close()
        print("Browser smoke passed: workflow tabs, light/dark, auth, fixture run/export availability, mobile width, sign-out; no paid calls.")
    finally:
        server.terminate()
        server.wait(timeout=10)
