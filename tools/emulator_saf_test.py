"""
Test na emulatorze Androida (GitHub Actions): miejsce kopii wybierane RAZ, potem zapis bez pytania.

    python3 tools/emulator_saf_test.py pl.matrixfinance.mobile shots/

Steruje aplikacją przez drzewo dostępności (uiautomator — Flutter udostępnia teksty przycisków):
  1. „Zacznij — bez komputera” › Kopia zapasowa › hasło,
  2. „Nowy plik w innym miejscu” › okno „Zapisz jako” (Pobrane) › Zapisz — plik niepusty,
  3. „Wskaż inny plik” › okno „Otwórz” › ten sam plik (jak z OneDrive: istniejący plik z prawem zapisu),
  4. „Zapisz kopię teraz” — zapis BEZ okna wyboru (plik się zmienia),
  5. zmiana danych (budżet koperty) — kopia zapisuje się SAMA po chwili.
"""

from __future__ import annotations

import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional

PKG = sys.argv[1] if len(sys.argv) > 1 else "pl.matrixfinance.mobile"
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "shots")
OUT.mkdir(parents=True, exist_ok=True)
FILE = "/sdcard/Download/MatrixFinance-kopia.mfx"
step_no = 0


def adb(*args: str, timeout: int = 60) -> str:
    r = subprocess.run(["adb", *args], capture_output=True, text=True, timeout=timeout)
    return (r.stdout or "") + (r.stderr or "")


def shot(name: str) -> None:
    global step_no
    step_no += 1
    with open(OUT / f"saf_{step_no:02d}_{name}.png", "wb") as fh:
        fh.write(subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True, timeout=60).stdout)


def nodes() -> List[Dict[str, str]]:
    for _ in range(3):
        adb("shell", "uiautomator", "dump", "/sdcard/ui.xml")
        raw = subprocess.run(["adb", "exec-out", "cat", "/sdcard/ui.xml"], capture_output=True,
                             timeout=60).stdout.decode("utf-8", "replace")
        if "<hierarchy" in raw:
            try:
                return [dict(n.attrib) for n in ET.fromstring(raw[raw.index("<hierarchy"):]).iter("node")]
            except ET.ParseError:
                pass
        time.sleep(1)
    return []


def label(n: Dict[str, str]) -> str:
    return f"{n.get('text', '')}\n{n.get('content-desc', '')}"


def matches(rx: "re.Pattern", n: Dict[str, str]) -> bool:
    return any(rx.search(v) for v in (n.get("text", ""), n.get("content-desc", "")) if v)


def hide_keyboard() -> None:
    """Chowa klawiaturę ekranową (BACK tylko wtedy, gdy jest widoczna — inaczej cofnąłby ekran)."""
    if "mInputShown=true" in adb("shell", "dumpsys", "input_method"):
        adb("shell", "input", "keyevent", "KEYCODE_BACK")
        time.sleep(1.5)


def screen_size() -> tuple:
    m = re.search(r"(\d+)x(\d+)", adb("shell", "wm", "size"))
    return (int(m.group(1)), int(m.group(2))) if m else (1080, 2400)


def scroll_down() -> None:
    """Przewija ekran w dół (elementy poza ekranem nie są widoczne w drzewie dostępności)."""
    w, h = screen_size()
    adb("shell", "input", "swipe", str(w // 2), str(int(h * 0.72)), str(w // 2), str(int(h * 0.38)), "400")
    time.sleep(1.2)


def find(pattern: str, timeout: float = 40, where: Optional[str] = None, pick: str = "first",
         scroll: bool = False) -> Dict[str, str]:
    rx = re.compile(pattern, re.I | re.S)
    end = time.time() + timeout
    seen: List[str] = []
    while time.time() < end:
        found = [n for n in nodes() if matches(rx, n) and (where is None or n.get("package") == where)]
        if found:
            if pick == "lowest":
                return max(found, key=lambda n: center(n)[1])
            return found[0]
        seen = [label(n).strip().replace("\n", " ")[:60] for n in nodes() if label(n).strip()]
        if scroll:
            scroll_down()
        time.sleep(1.5)
    shot("blad")
    raise SystemExit(f"Nie znaleziono „{pattern}”. Na ekranie: {seen[:40]}")


def center(n: Dict[str, str]) -> tuple:
    x1, y1, x2, y2 = map(int, re.findall(r"\d+", n["bounds"]))
    return (x1 + x2) // 2, (y1 + y2) // 2


def tap(n: Dict[str, str], wait: float = 2.0) -> None:
    x, y = center(n)
    adb("shell", "input", "tap", str(x), str(y))
    time.sleep(wait)


def tap_text(pattern: str, wait: float = 2.0, **kw) -> None:
    tap(find(pattern, **kw), wait)


def type_text(text: str) -> None:
    adb("shell", "input", "text", text)
    time.sleep(1)


def file_stat() -> tuple:
    """(rozmiar, czas zmiany w s) — adb łączy argumenty spacjami, więc format musi być w cudzysłowie."""
    out = adb("shell", f"stat -c '%s %Y' {FILE}").strip()
    m = re.search(r"(\d+) (\d+)", out)
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def wait_file(cond, timeout: float, what: str) -> tuple:
    end = time.time() + timeout
    st = file_stat()
    while time.time() < end:
        st = file_stat()
        if cond(st):
            return st
        time.sleep(2)
    shot("blad_plik")
    print(adb("shell", "ls", "-l", "/sdcard/Download/"))
    raise SystemExit(f"{what} — stan pliku: rozmiar {st[0]}, czas {st[1]}")


def current_package() -> str:
    out = adb("shell", "dumpsys", "window")
    m = re.search(r"mCurrentFocus=.*\{[^ ]+ [^ ]+ ([^/ }]+)", out)
    return m.group(1) if m else ""


def main() -> None:
    adb("shell", "rm", "-f", FILE)
    adb("shell", "am", "force-stop", PKG)
    adb("shell", "monkey", "-p", PKG, "-c", "android.intent.category.LAUNCHER", "1")
    for attempt in range(3):  # dotknięcie w trakcie uruchamiania Pythona bywa pomijane — wtedy ponawiamy
        tap_text(r"Zacznij — bez komputera", wait=4, timeout=120)
        try:
            find(r"Pierwsze kroki", timeout=30)
            break
        except SystemExit:
            if attempt == 2:
                raise
            print("Ekran się nie zmienił — ponawiam dotknięcie „Zacznij — bez komputera”")
    shot("pulpit")
    tap_text(r"^\s*Kopia zapasowa\s*$", wait=3)
    find(r"Utwórz plik w OneDrive")
    shot("kopia_zapasowa")

    field = next((n for n in nodes() if n.get("class") == "android.widget.EditText"), None)
    if field is None:
        raise SystemExit("Brak pola hasła")
    tap(field, 1.5)
    type_text("haslo1234")
    hide_keyboard()

    tap_text(r"Nowy plik w innym miejscu", wait=4, scroll=True)
    shot("okno_systemowe")
    pkg = current_package()
    print("Okno wyboru:", pkg)
    save = find(r"^\s*(save|zapisz)\s*$", timeout=30, where=None)
    if save.get("enabled") == "false":  # np. „Ostatnie” — trzeba wybrać folder
        tap_text(r"show roots|pokaż katalogi|pokaż źródła", wait=2)
        tap_text(r"^\s*(downloads|pobrane)\s*$", wait=2)
        save = find(r"^\s*(save|zapisz)\s*$", timeout=20)
    tap(save, 4)
    shot("po_wyborze")
    find(r"Obecna lokalizacja", timeout=40)
    size, created = wait_file(lambda st: st[0] > 100, 40, "Aplikacja nie zapisała kopii w nowym pliku")
    print(f"ZAPIS 1 (nowy plik w oknie „Zapisz jako”): {size} B ✓")
    shot("zapamietane")

    # jak z OneDrive: wskazanie ISTNIEJĄCEGO pliku w oknie „Otwórz” z uprawnieniem zapisu
    time.sleep(2)
    tap_text(r"Wskaż inny plik", wait=4, scroll=True)
    shot("okno_otworz")
    try:
        entry = find(r"^\s*MatrixFinance-kopia\.mfx\s*$", timeout=12)
    except SystemExit:
        tap_text(r"show roots|pokaż katalogi|pokaż źródła", wait=2)
        tap_text(r"^\s*(downloads|pobrane)\s*$", wait=3)
        entry = find(r"^\s*MatrixFinance-kopia\.mfx\s*$", timeout=20)
    tap(entry, 4)
    find(r"Obecna lokalizacja", timeout=40)
    size_o, first = wait_file(lambda st: st[1] > created, 40, "Zapis do wskazanego istniejącego pliku nie zadziałał")
    print(f"ZAPIS 2 (wskazany istniejący plik, jak w OneDrive): {size_o} B ✓")

    time.sleep(2)
    tap_text(r"Zapisz kopię teraz", wait=3, scroll=True)
    if current_package() not in ("", PKG) and "documentsui" in current_package():
        raise SystemExit("Kolejny zapis otworzył okno wyboru — plik nie został zapamiętany")
    size2, second = wait_file(lambda st: st[1] > first, 30, "Zapis bez pytania nie zmienił pliku")
    print(f"ZAPIS 3 (bez pytania o miejsce): {size2} B ✓")

    # zmiana danych -> kopia zapisuje się sama (po krótkiej chwili)
    back = min((n for n in nodes() if n.get("clickable") == "true" and n.get("package") == PKG),
               key=lambda n: center(n)[0] + center(n)[1])
    tap(back, 3)
    tap_text(r"^Koperty", wait=3, pick="lowest")
    tap_text(r"^\s*Jedzenie\s*$", wait=3, pick="lowest", scroll=True)
    budget = [n for n in nodes() if n.get("class") == "android.widget.EditText"]
    if len(budget) < 2:
        raise SystemExit("Brak pola budżetu koperty")
    tap(budget[1], 1.5)
    adb("shell", "input", "keyevent", "KEYCODE_MOVE_END")
    for _ in range(8):
        adb("shell", "input", "keyevent", "KEYCODE_DEL")
    type_text("450")
    hide_keyboard()
    tap_text(r"^\s*Zapisz\s*$", wait=3, pick="lowest")
    shot("po_zmianie")
    size3, third = wait_file(lambda st: st[1] > second, 60, "Kopia nie zapisała się sama po zmianie danych")
    print(f"ZAPIS 4 (sam, po zmianie danych): {size3} B ✓")
    shot("koniec")
    print("TEST ZAPAMIĘTANEGO PLIKU: OK")


if __name__ == "__main__":
    main()
