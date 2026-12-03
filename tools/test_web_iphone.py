"""
Test wersji przeglądarkowej w silniku Safari (WebKit) z profilem iPhone'a — uruchamiany w GitHub Actions.

    python tools/test_web_iphone.py http://localhost:8000/Matrix-Finance-Mobile/ zrzuty/

Sprawdza: start aplikacji (Python w przeglądarce), dane przykładowe, przejście po zakładkach oraz to,
że po ponownym otwarciu strony dane zostają (zapis w pamięci przeglądarki).
Teksty na ekranie odczytuje z drzewa dostępności Fluttera (semantics) i wypisuje do logu.
"""

import os
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

URL, OUT = sys.argv[1], Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
errors = []
console = []


def dump_console() -> None:
    print("==== KONSOLA PRZEGLĄDARKI (ostatnie wpisy) ====")
    for line in console[-120:]:
        print(line[:2000])


def texts(page) -> list:
    page.evaluate("""() => { const p = document.querySelector('flt-semantics-placeholder');
                             if (p) p.click(); }""")
    page.wait_for_timeout(800)
    return page.evaluate("""() => Array.from(document.querySelectorAll('flt-semantics, [aria-label]'))
        .map(e => (e.getAttribute('aria-label') || e.innerText || '').trim()).filter(t => t)""")


def wait_for_text(page, needle: str, timeout: float = 150) -> list:
    start = time.time()
    while time.time() - start < timeout:
        found = texts(page)
        if any(needle in t for t in found):
            return found
        page.wait_for_timeout(2000)
    page.screenshot(path=str(OUT / "blad.png"))
    dump_console()
    raise SystemExit(f"Nie pojawił się tekst „{needle}”. Na ekranie: {texts(page)[:30]}")


def _box(page, label: str):
    """Najmniejszy element, którego etykieta lub tekst zaczyna się od `label` (środek do dotknięcia)."""
    texts(page)
    return page.evaluate("""(label) => {
        const els = Array.from(document.querySelectorAll('flt-semantics, [role=button]'))
          .filter(e => (e.getAttribute('aria-label') || e.innerText || '').trim().startsWith(label));
        let best = null;
        for (const e of els) { const r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue;
          const a = r.width * r.height; if (!best || a < best.a) best = {a, x: r.x + r.width / 2, y: r.y + r.height / 2}; }
        return best; }""", label)


def scroll(page, dy: float) -> None:
    """Przewinięcie listy. Mobilny WebKit nie obsługuje kółka myszy — zdarzenie wysyłamy wtedy z JavaScriptu."""
    x, y = 200, page.viewport_size["height"] / 2
    if os.environ.get("MF_JS_WHEEL") != "1":
        try:
            page.mouse.move(x, y)
            page.mouse.wheel(0, dy)
            return
        except Exception:
            pass
    page.evaluate("""([x, y, dy]) => {
        const t = document.elementFromPoint(x, y) || document.querySelector('flutter-view') || document.body;
        t.dispatchEvent(new WheelEvent('wheel', {deltaY: dy, deltaMode: 0, clientX: x, clientY: y,
                                                 bubbles: true, cancelable: true, composed: true})); }""", [x, y, dy])


def tap(page, label: str) -> None:
    box = _box(page, label)
    height = page.viewport_size["height"]
    for _ in range(8):  # element poniżej paska kart albo jeszcze niewczytany — przewiń listę
        if box and box["y"] <= height - 110:
            break
        if not box and page.get_by_text(label).count():
            break  # widoczny tekst bez własnego węzła — kliknięcie przez get_by_text
        scroll(page, min(600, box["y"] - height / 2) if box else 500)
        page.wait_for_timeout(900)
        box = _box(page, label)
    if box:
        page.mouse.click(box["x"], box["y"])
    else:
        page.get_by_text(label).first.click(force=True)
    page.wait_for_timeout(2500)


with sync_playwright() as p:
    engine = os.environ.get("MF_BROWSER", "webkit")  # lokalnie bez WebKita: MF_BROWSER=chromium
    exe = os.environ.get("MF_BROWSER_PATH")  # np. gotowy Chromium w kontenerze
    browser = getattr(p, engine).launch(**({"executable_path": exe} if exe else {}))
    device = {k: v for k, v in p.devices["iPhone 15"].items() if engine == "webkit" or k != "default_browser_type"}
    ctx = browser.new_context(**device)
    page = ctx.new_page()
    def on_console(m) -> None:
        console.append(f"[{m.type}] {m.text}")
        if m.type == "error":
            errors.append(m.text)

    page.on("console", on_console)
    page.on("pageerror", lambda e: (errors.append(str(e)), console.append(f"[pageerror] {e}")))
    page.on("worker", lambda w: console.append(f"[worker] {w.url}"))
    t0 = time.time()
    page.goto(URL, wait_until="load")
    found = wait_for_text(page, "Wypróbuj na danych przykładowych")
    print(f"START OK po {time.time() - t0:.0f} s. Ekran powitalny: {found[:8]}")
    page.screenshot(path=str(OUT / "1_start.png"))
    tap(page, "Wypróbuj na danych przykładowych")
    found = wait_for_text(page, "Do wydania")
    print("PULPIT OK:", [t for t in found if len(t) < 60][:25])
    page.screenshot(path=str(OUT / "2_pulpit.png"))
    for tab in ("Transakcje", "Koperty", "Konta", "Więcej"):
        tap(page, tab)
        page.screenshot(path=str(OUT / f"3_{tab.lower()}.png"))
        print(f"{tab}: {[t for t in texts(page) if len(t) < 60][:12]}")
    # pełna wersja: działy programu na komputer w „Więcej”
    # oczekiwane teksty z górnej części ekranu (listy przewijane ładują tylko to, co widać)
    for section, needle in (("Cele", "Wakacje"), ("Kalendarz", "koniec lokaty"), ("Raporty", "Stopa oszczędności"),
                            ("Automaty", "Stałe koszty miesięcznie")):
        tap(page, section)
        found = wait_for_text(page, needle, 60)
        print(f"{section.upper()}: {[t for t in found if len(t) < 60][:10]}")
        page.screenshot(path=str(OUT / f"3_{section.lower()}.png"))
        tap(page, "Wróć")
        wait_for_text(page, "PLANOWANIE", 30)
    tap(page, "Szukaj wszędzie")
    wait_for_text(page, "Szukam we wszystkich miesiącach", 60)
    page.keyboard.type("Biedronka")
    page.keyboard.press("Enter")
    found = wait_for_text(page, "Wyniki:", 60)
    print("SZUKAJ WSZĘDZIE:", [t for t in found if len(t) < 60][:8])
    page.screenshot(path=str(OUT / "3_szukaj.png"))
    tap(page, "Pulpit")
    tap(page, "Analiza i doradca")
    found = wait_for_text(page, "Wydano do dziś")
    print("ANALIZA:", [t for t in found if len(t) < 70][:14])
    page.screenshot(path=str(OUT / "3_analiza.png"))
    tap(page, "Wróć")
    wait_for_text(page, "Do wydania", 30)
    # trwałość: ponowne otwarcie strony -> od razu pulpit z danymi (bez ekranu powitalnego)
    page.reload(wait_until="load")
    found = wait_for_text(page, "Do wydania")
    assert not any("Wypróbuj na danych przykładowych" in t for t in found), "dane nie zostały zapamiętane"
    print("PO PONOWNYM OTWARCIU: dane zachowane ✓")
    page.screenshot(path=str(OUT / "4_po_ponownym_otwarciu.png"))

    # tryb „Bez komputera” na czystym iPhonie (nowa pamięć przeglądarki)
    ctx2 = browser.new_context(**device)
    page = ctx2.new_page()
    page.on("console", on_console)
    page.on("pageerror", lambda e: (errors.append(str(e)), console.append(f"[pageerror] {e}")))
    page.goto(URL, wait_until="load")
    wait_for_text(page, "Zacznij — bez komputera")
    tap(page, "Zacznij — bez komputera")
    found = wait_for_text(page, "Pierwsze kroki")
    print("BEZ KOMPUTERA — PULPIT:", [t for t in found if len(t) < 70][:12])
    page.screenshot(path=str(OUT / "5_bez_komputera.png"))
    tap(page, "Kopia zapasowa")
    found = wait_for_text(page, "Zapisz kopię")
    print("KOPIA ZAPASOWA:", [t for t in found if len(t) < 70][:12])
    page.screenshot(path=str(OUT / "6_kopia_zapasowa.png"))
    page.reload(wait_until="load")
    found = wait_for_text(page, "Pierwsze kroki")
    assert not any("Zacznij — bez komputera" in t for t in found), "tryb bez komputera nie został zapamiętany"
    print("BEZ KOMPUTERA PO PONOWNYM OTWARCIU: zachowane ✓")
    browser.close()

python_errors = [e for e in errors if "Traceback" in e or "Error" in e and "favicon" not in e]
print("Błędy konsoli:", python_errors[:10] or "brak")
if any("Traceback" in e for e in python_errors):
    raise SystemExit("Błąd Pythona w przeglądarce")
print("TEST WERSJI NA IPHONE: OK")
