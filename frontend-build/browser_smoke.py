"""Optional real-browser regression; fixture-only, no provider access.
Run from repo: python frontend-build/browser_smoke.py
Requires Playwright and a Chromium executable (SVARATRACE_TEST_CHROMIUM optional).
"""
import os
import io
import wave
import re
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
                    page.wait_for_timeout(180)
                    Path(out).mkdir(parents=True, exist_ok=True)
                    page.screenshot(path=str(Path(out)/name))
            shot("overview-light.png")
            page.locator("#hero-open").click()
            page.locator("#workspace-password").wait_for()
            page.locator("#workspace-password").fill("fixture-test-password")
            shot("signin-light.png")
            page.locator("#signin-submit.boardui-control").click()
            page.locator("#case-list li").first.wait_for()
            page.set_viewport_size({"width":1858,"height":950})
            expect(page.locator("#boardui-dashboard-overview .svara-dashboard-kpis")).to_be_visible()
            expect(page.locator("#boardui-dashboard-overview")).to_contain_text("Curated test cases")
            expect(page.locator("#boardui-dashboard-overview")).to_contain_text("84")
            expect(page.locator("#boardui-dashboard-overview")).to_contain_text("21")
            # Empty database/fresh sign-in: all sidebar destinations must open
            # immediately, before any evaluation or provider request.
            for button, panel in [("jump-evidence","run-evidence-panel"),("jump-compare","compare-panel"),("jump-history","run-history"),("jump-suites","product-suites"),("jump-case","selected-case-panel")]:
                page.locator("#"+button).click()
                expect(page.locator("#"+panel)).to_be_visible()
                expect(page.locator("#"+button)).to_have_attribute("aria-current","page")
            expect(page.locator("#jump-case")).to_have_attribute("aria-current","page")
            expect(page.locator("#product-suites")).to_be_hidden()
            assert page.locator(".dashboard-sidebar .dashboard-nav-row").count() == 5
            shot("benchmark-runner-light.png")
            with page.expect_response(lambda response: response.url.endswith("/api/runs") and response.request.method=="POST") as fixture:
                page.locator("#run-button.boardui-control").click()
            fixture_data = fixture.value.json()
            page.locator("#export-button:not([disabled])").wait_for()
            expect(page.locator("#jump-evidence")).to_have_attribute("aria-current","page")
            expect(page.locator("#selected-case-panel")).to_be_hidden()
            expect(page.locator("#boardui-evidence-metrics .svara-evidence-kpis")).to_be_visible()
            expect(page.locator("#boardui-evidence-metrics")).to_contain_text("0.0%")
            shot("evidence-light.png")
            assert page.locator("#advisory-section").is_hidden()
            assert page.locator("#run-button").inner_text().strip().endswith("Run evaluation")
            page.locator("#jump-compare").click()
            expect(page.locator("#compare-panel")).to_be_visible()
            expect(page.locator("#run-evidence-panel")).to_be_hidden()
            page.locator("#jump-history").click()
            expect(page.locator("#run-history")).to_be_visible()
            expect(page.locator("#boardui-history-table table")).to_be_visible()
            expect(page.locator("#boardui-history-table").get_by_role("button",name="Inspect ta-01 fixture run")).to_be_visible()
            page.locator("#boardui-history-scope button").first.click()
            page.get_by_role("option",name="Selected case").click()
            expect(page.locator("#history-scope")).to_have_value("selected")
            page.locator("#boardui-history-table").get_by_role("button",name="Inspect ta-01 fixture run").click()
            expect(page.locator("#run-evidence-panel")).to_be_visible()
            page.locator("#jump-history").click()
            shot("history-light.png")
            page.locator("#jump-suites").click()
            expect(page.locator("#product-suites")).to_be_visible()
            expect(page.locator("#run-history")).to_be_hidden()
            shot("suites-light.png")
            page.locator("#jump-case").click()
            expect(page.locator("#selected-case-panel")).to_be_visible()
            expect(page.locator("#boardui-recent-runs table")).to_be_visible()
            expect(page.locator("#boardui-recent-runs")).to_contain_text("ta-01")
            page.locator("#theme-toggle").click()
            assert page.locator("html").get_attribute("data-theme") == "dark"
            shot("benchmark-runner-dark.png")
            page.set_viewport_size({"width":390,"height":844})
            page.wait_for_timeout(150)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "unexpected horizontal viewport overflow"
            shot("workspace-mobile-dark.png")
            page.locator("#jump-suites").click()
            expect(page.locator("#product-suites")).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            shot("suites-mobile-dark.png")
            page.locator("#theme-toggle").click()
            assert page.locator("html").get_attribute("data-theme") == "light"
            page.locator("#signout-button").click()
            page.locator("#hero-open").wait_for()
            assert page.locator("#signout-button").is_hidden()
            page.locator("#hero-open").click()
            page.locator("#workspace-password").wait_for()
            # Mock provider UI state only: no live API request leaves this browser.
            page.route("**/api/health", lambda route: route.fulfill(json={"live_available":True,"pro_available":True,"analysis_available":True,"translation_available":True,"prism_available":True,"dictate_available":True}))
            page.route("**/api/runs", lambda route: route.fulfill(json={**fixture_data,"case_id":route.request.post_data_json["case_id"],"mode":"live","tts_model":"flash","model":"Mock provider UI test only","run_id":"a"*32,"history_saved":True,"audio_url":"/api/audio/mock-ui-test"}))
            page.route("**/api/runs/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/advisory/analysis",lambda route:route.fulfill(json={"run_id":"a"*32,"action":"analysis","advisory":True,"result":{"summary":"Mock analysis result for UI verification only","differences":[],"possible_causes":[],"next_steps":[]}}))
            wav = io.BytesIO()
            with wave.open(wav, "wb") as output:
                output.setnchannels(1); output.setsampwidth(2); output.setframerate(8000)
                output.writeframes(b"\x00\x00"*800)
            page.route("**/api/audio/mock-ui-test",lambda route:route.fulfill(body=wav.getvalue(),content_type="audio/wav"))
            def advisory_mock(action, result):
                page.route("**/api/runs/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/advisory/"+action,lambda route:route.fulfill(json={"run_id":"a"*32,"action":action,"advisory":True,"result":result}))
            advisory_mock("translation", {"status":"completed","model":"mock","notes":"Mock English review only","reference_translation":"Train at nine","transcript_translation":"Train at nine"})
            advisory_mock("prism", {"status":"completed","notes":"Mock semantic choices only","meaning_agreement":{"choice":"equivalent","confidence":.5},"critical_meaning":{"choice":"preserved","confidence":.5}})
            advisory_mock("dictate", {"status":"degraded","notes":"Mock raw fallback only","transcript":"Mock raw text","text":"Mock raw text","usage":{"audio_duration_s":None,"words":None,"llm_input_tokens":None,"llm_output_tokens":None}})
            page.locator("#workspace-password").fill("fixture-test-password")
            page.locator("#signin-submit").click()
            page.locator("#case-list li").first.wait_for()
            page.locator("#live-mode").check(force=True)
            page.locator("#run-button").click()
            page.locator("#advisory-analysis:not([disabled])").wait_for()
            page.locator("#advisory-analysis").click()
            expect(page.locator("#advisory-analysis")).to_have_attribute("aria-pressed","true")
            expect(page.locator("#advisory-analysis-state")).to_contain_text("Completed")
            page.set_viewport_size({"width":1440,"height":900})
            page.locator("#workspace-title").evaluate("(element)=>{element.textContent='Mock provider · UI verification only (no live calls)'}")
            page.locator("#connection-text").evaluate("(element)=>{element.textContent='Mock provider test · no live calls'}")
            page.locator("#advisory-analysis").scroll_into_view_if_needed()
            shot("mock-advisory-selected-light.png")
            for action, expected_state in [("translation","Completed"),("prism","Completed"),("dictate","Degraded")]:
                button=page.locator("#advisory-"+action)
                button.click()
                expect(button).to_have_attribute("aria-pressed","true")
                expect(page.locator("#advisory-"+action+"-state")).to_contain_text(expected_state)
                assert page.locator("#advisory-analysis-state").inner_text().startswith("Completed")
            assert page.locator("#advisory-result article").count() == 4
            page.locator("#advisory-dictate").scroll_into_view_if_needed()
            shot("mock-advisory-all-states-light.png")
            # Explicitly verify a skipped response and a provider error too.
            advisory_mock("translation",{"status":"unsupported","notes":"Mock unsupported test; provider not called"})
            page.locator("#advisory-translation").click()
            expect(page.locator("#advisory-translation-state")).to_contain_text("Skipped")
            page.route("**/api/runs/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/advisory/prism",lambda route:route.fulfill(status=502,json={"detail":"Mock provider failure; no paid call"}))
            page.locator("#advisory-prism").click()
            expect(page.locator("#advisory-prism-state")).to_contain_text("Failed")
            assert page.locator("#advisory-result article").count() == 4
            assert not errors, errors
            # Optional actual previous-release cached JS/CSS regression. The new
            # shell must remain usable even when served older unversioned assets.
            for legacy_var, asset in [("SVARATRACE_TEST_LEGACY_APP_JS","app.js"),("SVARATRACE_TEST_LEGACY_PRODUCT_CSS","product-design.css")]:
                legacy = os.getenv(legacy_var)
                if not legacy:
                    continue
                old = browser.new_page(viewport={"width":1440,"height":900})
                old_errors=[]
                old.on("pageerror",lambda error:old_errors.append(str(error)))
                def stale_asset(route):
                    route.fulfill(path=legacy,content_type="application/javascript" if asset.endswith(".js") else "text/css")
                old.route(re.compile(r"/"+re.escape(asset)+r"\?v=[0-9a-f]+$"),stale_asset)
                old.goto(base,wait_until="networkidle")
                old.locator("#hero-open").click()
                old.locator("#workspace-password").fill("fixture-test-password")
                old.locator("#signin-submit").click()
                old.locator("#case-list li").first.wait_for()
                for button,panel in [("jump-compare","compare-panel"),("jump-history","run-history"),("jump-suites","product-suites")]:
                    old.locator("#"+button).click()
                    expect(old.locator("#"+panel)).to_be_visible()
                assert not old_errors, old_errors
                old.close()
                print("Stale asset recovery passed: "+asset)
            browser.close()
        print("Browser smoke passed: workflow tabs, light/dark, auth, fixture run/export, five workspace views, mobile width, sign-out, actual BoardUI stat cards/table/select, real fixture, all four mock advisory states and retained results; no paid calls.")
    finally:
        server.terminate()
        server.wait(timeout=10)
