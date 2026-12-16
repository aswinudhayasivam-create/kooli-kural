"""End-to-end walk of the prototype in a real Chrome, at phone width.

Run against a live server:
    python3 scripts/screens.py http://127.0.0.1:8011 /tmp/shots
"""

from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8011"
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "/tmp/shots")
OUT.mkdir(parents=True, exist_ok=True)

TAMIL_NOTE = (
    "நான் ஒரு கடையில் உதவியாளரா வேலை செய்றேன். "
    "நாளைக்கு 400 ரூபாய் கொடுத்தாங்க. "
    "இந்த வாரம் 60 மணி நேரம் வேலை செஞ்சேன்."
)

failures: list[str] = []


def check(condition: bool, label: str) -> None:
    print(("  ok   " if condition else "  FAIL ") + label)
    if not condition:
        failures.append(label)


with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path="/usr/bin/google-chrome",
        args=["--no-sandbox", "--disable-dev-shm-usage"],
    )

    # ---- phone width -------------------------------------------------
    ctx = browser.new_context(
        viewport={"width": 390, "height": 844},
        device_scale_factor=2,
        is_mobile=True,
        has_touch=True,
        locale="ta-IN",
    )
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

    page.goto(BASE, wait_until="networkidle")
    page.screenshot(path=str(OUT / "01-home-phone.png"), full_page=True)
    check(page.is_visible("#step1"), "step 1 visible on load")
    check(page.is_hidden("#step2"), "step 2 hidden on load")

    # ---- the microphone button ---------------------------------------
    has_speech = page.evaluate(
        "!!(window.SpeechRecognition || window.webkitSpeechRecognition)")
    print("  info speech recognition present in this browser: %s" % has_speech)
    if has_speech:
        page.click("#mic")
        page.wait_for_timeout(1500)
        listening = page.eval_on_selector("#mic", "el => el.classList.contains('listening')")
        state_text = page.inner_text("#micstate")
        check(listening or state_text.strip() != "",
              "mic button starts and reports its state")
        if listening:
            page.click("#mic")

    # ---- type a note (the same path a finished voice note takes) ------
    page.fill("#transcript", TAMIL_NOTE)
    page.click("#tostep2")
    page.wait_for_selector("#step2", state="visible", timeout=8000)
    page.screenshot(path=str(OUT / "02-correct-phone.png"), full_page=True)

    check(page.input_value("#f_class") == "Shop Assistant", "class read as Shop Assistant")
    check(page.input_value("#f_hours") == "60", "hours read as 60")
    check(page.input_value("#f_paid") == "400", "amount read as 400")
    check(page.input_value("#f_period") == "day", "period read as per day")
    check(page.is_visible("#readback"), "transcript read back for correction")

    # ---- compute -----------------------------------------------------
    page.select_option("#f_zone", "A")
    page.fill("#f_days", "6")
    api: list[str] = []
    page.on("response", lambda r: api.append(f"{r.status} {r.url}") if "/api/" in r.url else None)
    page.click("#compute")
    try:
        page.wait_for_selector("#step3", state="visible", timeout=8000)
    except Exception:
        print("  compute did not finish; api calls: " + ", ".join(api))
        print("  error box: " + page.inner_text("#err2"))
        raise
    page.screenshot(path=str(OUT / "03-result-phone.png"), full_page=True)

    result_text = page.inner_text("#result")
    check("4,861.44" in result_text, "minimum 4,861.44 shown")
    check("2,461.44" in result_text, "shortfall 2,461.44 shown")
    check("G.O.(2D) No.65" in result_text, "notification cited on the result")

    # ---- the slip ----------------------------------------------------
    page.click("#mkslip")
    page.wait_for_url("**/s/**", timeout=15000)
    slip_url = page.url
    pdf_path = OUT / "slip.pdf"
    urllib.request.urlretrieve(slip_url, pdf_path)
    check(pdf_path.read_bytes()[:4] == b"%PDF", "slip is a PDF")
    check(pdf_path.stat().st_size > 10000, "slip is more than a stub")

    # ---- the other pages, at phone width -----------------------------
    for name, path in (("04-rates-phone.png", "/rates"), ("05-pattern-phone.png", "/pattern")):
        page.goto(BASE + path, wait_until="networkidle")
        page.screenshot(path=str(OUT / name), full_page=True)
        check(page.title() != "", f"{path} rendered")

    # ---- second case: security guard, monthly rate, no shortfall -----
    page.goto(BASE, wait_until="networkidle")
    page.fill("#transcript",
              "I am a security guard in Coimbatore. I worked 48 hours this week, "
              "6 days. They pay 22000 per month.")
    page.click("#tostep2")
    page.wait_for_selector("#step2", state="visible", timeout=8000)
    check(page.input_value("#f_employment") == "security",
          "employment read as security guards")
    zone_options = page.eval_on_selector_all("#f_zone option", "els => els.map(e => e.value)")
    check(zone_options == ["A", "B", "C"], "security schedule offers three zones")
    check(page.input_value("#f_hours") == "48", "hours read as 48")
    check(page.input_value("#f_period") == "month", "period read as per month")

    page.click("#compute")
    try:
        page.wait_for_selector("#step3", state="visible", timeout=8000)
    except Exception:
        print("  error box: " + page.inner_text("#err2"))
        raise
    page.screenshot(path=str(OUT / "08-no-shortfall-phone.png"), full_page=True)
    text = page.inner_text("#result")
    check("குறைந்தபட்ச ஊதியம் கொடுக்கப்பட்டுள்ளது" in text, "no-shortfall verdict shown")
    check("G.O.(2D) No.81" in text, "security notification cited")

    page.click("#mkslip")
    page.wait_for_url("**/s/**", timeout=15000)
    urllib.request.urlretrieve(page.url, OUT / "slip-security.pdf")

    check(not errors, "no javascript errors: " + "; ".join(errors[:3]))
    ctx.close()

    # ---- desktop widths ----------------------------------------------
    desk = browser.new_context(viewport={"width": 1280, "height": 900})
    dp = desk.new_page()
    dp.goto(BASE, wait_until="networkidle")
    dp.screenshot(path=str(OUT / "06-home-desktop.png"), full_page=True)
    dp.goto(BASE + "/rates", wait_until="networkidle")
    dp.screenshot(path=str(OUT / "07-rates-desktop.png"), full_page=True)
    desk.close()

    browser.close()

print()
if failures:
    print(f"{len(failures)} check(s) failed")
    for f in failures:
        print("  - " + f)
    sys.exit(1)
print("all checks passed")
