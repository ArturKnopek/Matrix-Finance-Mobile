"""
Test na emulatorze Androida (GitHub Actions): zapamiętane pliki i synchronizacja z komputerem.

    python3 tools/emulator_saf_test.py pl.matrixfinance.mobile shots/

Steruje aplikacją przez drzewo dostępności (uiautomator — Flutter udostępnia teksty przycisków).

A. Kopia zapasowa (bez komputera) — miejsce wybierane RAZ, potem zapis bez pytania:
  1. „Zacznij — bez komputera” › Kopia zapasowa › hasło,
  2. wybór dysku „Inne miejsce” › „Zapisz plik kopii” › okno „Zapisz jako” (Pobrane) › Zapisz — plik niepusty,
  3. „Zmień miejsce” › „Inne miejsce” › „Plik już tam jest — wskaż go” › okno „Otwórz” › ten sam plik,
  4. „Zapisz kopię teraz” — zapis BEZ okna wyboru (plik się zmienia),
  5. zmiana danych (budżet koperty) — kopia zapisuje się SAMA po chwili.

B. Obieg telefon ↔ komputer (jak z Dyskiem Google; „komputer” = ten sam silnik, tools/pc_sim.py):
  1. komputer zapisuje MatrixFinance.mfsync w folderze (tu: Pobrane w emulatorze),
  2. telefon: „Połącz z programem na komputerze” › hasło › przycisk dysku (Dysk Google) › „Otwórz”
     MatrixFinance.mfsync (dane wczytane od razu; plik leży w pamięci telefonu, więc krok 2 dopasowuje się do niego)
     › „Zapisz” telefon-XXXXXX.mfops obok,
  3. wydatek na telefonie — plik zmian zapisuje się SAM; komputer go przyjmuje (wydatek jest w bazie komputera),
  4. komputer zapisuje nowe dane — telefon po powrocie do aplikacji wczytuje je SAM i zmiana znika z listy
     „Czeka na komputer” (bez żadnego ręcznego wysyłania ani pobierania).
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional

PKG = sys.argv[1] if len(sys.argv) > 1 else "pl.matrixfinance.mobile"
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "shots")
OUT.mkdir(parents=True, exist_ok=True)
DL = "/sdcard/Download"
FILE = f"{DL}/MatrixFinance-kopia.mfx"
SNAP = f"{DL}/MatrixFinance.mfsync"
PASSWORD = "haslo-sync"
TOOLS = Path(__file__).resolve().parent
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


def scroll_down(up: bool = False) -> None:
    """Przewija ekran w dół / w górę (elementy poza ekranem nie są widoczne w drzewie dostępności)."""
    w, h = screen_size()
    a, b = (int(h * 0.38), int(h * 0.72)) if up else (int(h * 0.72), int(h * 0.38))
    adb("shell", "input", "swipe", str(w // 2), str(a), str(w // 2), str(b), "400")
    time.sleep(1.2)


def find(pattern: str, timeout: float = 40, where: Optional[str] = None, pick: str = "first",
         scroll: bool = False, shoot: bool = True) -> Dict[str, str]:
    rx = re.compile(pattern, re.I | re.S)
    end = time.time() + timeout
    seen: List[str] = []
    tries = 0
    while time.time() < end:
        found = [n for n in nodes() if matches(rx, n) and (where is None or n.get("package") == where)]
        if found:
            if pick == "lowest":
                return max(found, key=lambda n: center(n)[1])
            return found[0]
        seen = [label(n).strip().replace("\n", " ")[:60] for n in nodes() if label(n).strip()]
        if scroll:  # 4× w dół, potem 6× w górę (element mógł zostać nad widocznym fragmentem)
            scroll_down(up=(tries % 10) >= 4)
            tries += 1
        time.sleep(1.5)
    if shoot:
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


def launch() -> None:
    adb("shell", "monkey", "-p", PKG, "-c", "android.intent.category.LAUNCHER", "1")


def solo_backup() -> None:
    print("== A. kopia zapasowa: miejsce wybierane raz ==")
    adb("shell", "rm", "-f", FILE)
    adb("shell", "am", "force-stop", PKG)
    launch()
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
    find(r"Gdzie zapisywać kopię")
    shot("kopia_zapasowa")

    field = next((n for n in nodes() if n.get("class") == "android.widget.EditText"), None)
    if field is None:
        raise SystemExit("Brak pola hasła")
    tap(field, 1.5)
    type_text("haslo1234")
    hide_keyboard()

    tap_text(r"^\s*Inne miejsce", wait=3, scroll=True)  # wybór dysku: inne miejsce (pamięć telefonu)
    find(r"Kopia zapasowa — Inne miejsce", timeout=20)
    shot("kopia_dysk")
    tap_text(r"^\s*Zapisz plik kopii\s*$", wait=4)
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
    find(r"Obecna lokalizacja", timeout=40, scroll=True)
    size, created = wait_file(lambda st: st[0] > 100, 40, "Aplikacja nie zapisała kopii w nowym pliku")
    print(f"ZAPIS 1 (nowy plik w oknie „Zapisz jako”): {size} B ✓")
    shot("zapamietane")

    # jak z OneDrive: „Zmień miejsce” › dysk › „Plik już tam jest — wskaż go” (okno „Otwórz”, prawo zapisu)
    time.sleep(2)
    tap_text(r"^\s*Zmień miejsce\s*$", wait=3, scroll=True)
    tap_text(r"^\s*Inne miejsce", wait=3)
    tap_text(r"^\s*Plik już tam jest — wskaż go\s*$", wait=4)
    shot("okno_otworz")
    try:
        entry = find(r"^\s*MatrixFinance-kopia\.mfx\s*$", timeout=12)
    except SystemExit:
        tap_text(r"show roots|pokaż katalogi|pokaż źródła", wait=2)
        tap_text(r"^\s*(downloads|pobrane)\s*$", wait=3)
        entry = find(r"^\s*MatrixFinance-kopia\.mfx\s*$", timeout=20)
    tap(entry, 4)
    find(r"Obecna lokalizacja", timeout=40, scroll=True)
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
    size3, third = wait_file(lambda st: st[1] > second and st[0] > 100, 60, "Kopia nie zapisała się sama po zmianie danych")
    print(f"ZAPIS 4 (sam, po zmianie danych): {size3} B ✓")
    shot("koniec")
    print("TEST ZAPAMIĘTANEGO PLIKU: OK")


# ---------------------------------------------------------------------------- B. telefon <-> komputer

def pc(work: Path, *args: str) -> dict:
    """„Program na komputerze” (ten sam silnik) — init / sync na folderze work/folder."""
    r = subprocess.run([sys.executable, str(TOOLS / "pc_sim.py"), str(work), *args], capture_output=True,
                       text=True, timeout=120)
    if r.returncode:
        raise SystemExit(f"Symulator komputera: błąd\n{r.stdout}\n{r.stderr}")
    out = json.loads(r.stdout.strip().splitlines()[-1])
    print(f"KOMPUTER: {out['summary']} · przyjęte {out['applied']}, odrzucone {out['rejected']}, "
          f"pliki {out['processed']}" + (f" · pominięte {out['skipped']}" if out["skipped"] else ""))
    return out


def push_snapshot(work: Path, first: bool) -> None:
    """Komputer zapisał MatrixFinance.mfsync — w folderze telefonu (za 1. razem nowy plik, potem W MIEJSCU,
    jak Dysk Google / OneDrive aktualizują istniejący plik)."""
    src = str(work / "folder" / "MatrixFinance.mfsync")
    if first:
        print(adb("push", src, SNAP).strip().splitlines()[-1])
        adb("shell", "am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE",
            "-d", f"file://{SNAP}")
        time.sleep(3)
    else:
        adb("push", src, "/data/local/tmp/mf.mfsync")
        adb("shell", f"cat /data/local/tmp/mf.mfsync > {SNAP}")
    print("komputer → folder:", adb("shell", f"ls -l {SNAP}").strip())


def ops_files() -> List[str]:
    names = adb("shell", f"ls {DL}").split()
    return [n for n in names if re.match(r"^telefon-[0-9a-f]{6}.*\.mfops$", n)]


def stat(path: str) -> tuple:
    m = re.search(r"(\d+) (\d+)", adb("shell", f"stat -c '%s %Y' {path}"))
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def wait_for(cond, timeout: float, what: str):
    end = time.time() + timeout
    while time.time() < end:
        value = cond()
        if value:
            return value
        time.sleep(2)
    shot("blad_plik")
    print(adb("shell", "ls", "-l", DL))
    raise SystemExit(what)


def pick_document(name: str) -> None:
    """Okno „Otwórz”: plik `name` (Ostatnie, albo menu › Pobrane, albo pamięć urządzenia › Download)."""
    rx = rf"^\s*{re.escape(name)}\s*$"
    try:
        tap(find(rx, timeout=10, shoot=False), 4)
        return
    except SystemExit:
        pass
    tap_text(r"show roots|pokaż katalogi|pokaż źródła", wait=2)
    tap_text(r"^\s*(downloads|pobrane)\s*$", wait=3)
    try:
        tap(find(rx, timeout=15, shoot=False), 4)
        return
    except SystemExit:
        pass
    tap_text(r"show roots|pokaż katalogi|pokaż źródła", wait=2)  # pamięć urządzenia (np. „sdk_gphone64_x86_64”)
    tap(find(r"gphone|^\s*(internal storage|pamięć wewnętrzna)", timeout=10), 3)
    tap_text(r"^\s*Download\s*$", wait=3)
    tap(find(rx, timeout=20), 4)


def press_save() -> None:
    """Okno „Zapisz jako”: przycisk Zapisz (gdy nieaktywny — najpierw folder Pobrane)."""
    save = find(r"^\s*(save|zapisz)\s*$", timeout=30)
    if save.get("enabled") == "false":
        tap_text(r"show roots|pokaż katalogi|pokaż źródła", wait=2)
        tap_text(r"^\s*(downloads|pobrane)\s*$", wait=2)
        save = find(r"^\s*(save|zapisz)\s*$", timeout=20)
    tap(save, 5)


def pc_sync() -> None:
    print("== B. obieg telefon ↔ komputer (wybór dysku, potem samo) ==")
    work = Path(tempfile.mkdtemp(prefix="mf_komputer_"))
    pc(work, "init", PASSWORD)
    adb("shell", "am", "force-stop", PKG)
    adb("shell", "pm", "clear", PKG)  # świeża instalacja telefonu
    for name in ops_files():
        adb("shell", "rm", "-f", f"{DL}/{name}")
    adb("shell", "rm", "-f", SNAP)
    push_snapshot(work, first=True)
    launch()
    for attempt in range(3):
        tap_text(r"Połącz z programem na komputerze", wait=4, timeout=150, scroll=True)
        try:
            find(r"Połącz z komputerem — wybierz dysk", timeout=30)
            break
        except SystemExit:
            if attempt == 2:
                raise
            print("Ekran się nie zmienił — ponawiam dotknięcie „Połącz z programem na komputerze”")
    shot("pc_polacz")
    field = next((n for n in nodes() if n.get("class") == "android.widget.EditText"), None)
    if field is None:
        raise SystemExit("Brak pola hasła synchronizacji")
    tap(field, 1.5)
    type_text(PASSWORD)
    hide_keyboard()

    # wybór dysku „Dysk Google”, a plik leży w pamięci telefonu — krok 2 dopasowuje się do miejsca pliku
    tap_text(r"^\s*Dysk Google\s*$", wait=3, scroll=True)
    find(r"Krok 1 z 2", timeout=20)
    shot("pc_krok1")
    tap_text(r"^\s*Wskaż plik\s*$", wait=4)
    print("Okno wyboru:", current_package())
    pick_document("MatrixFinance.mfsync")
    find(r"Krok 2 z 2", timeout=60)  # dane z komputera wczytane (hasło pasuje)
    shot("pc_krok2")
    tap_text(r"^\s*Zapisz plik zmian\s*$", wait=4)
    press_save()
    ops = wait_for(ops_files, 40, "Telefon nie zapisał pliku zmian obok pliku z komputera")[0]
    ops_path = f"{DL}/{ops}"
    wait_for(lambda: stat(ops_path)[0] > 50, 40, "Plik zmian jest pusty (zapis próbny nie zadziałał)")
    find(r"^\s*Synchronizuj teraz\s*$", timeout=40, scroll=True)
    print(f"POŁĄCZONO (wybór dysku): {ops} ({stat(ops_path)[0]} B) ✓")
    shot("pc_polaczono")
    if any(re.search(r"Czeka na komputer", label(n)) for n in nodes()):
        raise SystemExit("Po połączeniu są zmiany czekające — nie powinno ich być")

    # wydatek na telefonie -> plik zmian zapisuje się SAM
    before = stat(ops_path)
    tap_text(r"^\s*Wróć\s*$", wait=3)
    tap_text(r"^Koperty", wait=3, pick="lowest")
    tap_text(r"\bJedzenie\b", wait=3, scroll=True)
    tap_text(r"(?m)^\s*Wydatek z koperty\s*$", wait=3)
    find(r"Nowa transakcja", timeout=20)
    amount = next((n for n in nodes() if n.get("class") == "android.widget.EditText"), None)
    if amount is None:
        raise SystemExit("Brak pola kwoty")
    tap(amount, 1.5)
    type_text("37,50")
    hide_keyboard()
    shot("pc_wydatek")
    tap_text(r"^\s*Zapisz\s*$", wait=3, pick="lowest", scroll=True)
    wait_for(lambda: stat(ops_path)[1] > before[1] and stat(ops_path)[0] > before[0], 75,
             "Plik zmian nie zapisał się sam po dodaniu wydatku")
    time.sleep(3)  # zapis w miejscu: niech się skończy, zanim „komputer” go odczyta
    print(f"ZMIANA zapisana sama: {stat(ops_path)[0]} B ✓")

    # komputer przyjmuje zmiany z pliku telefonu
    adb("pull", ops_path, str(work / "folder" / ops))
    got = pc(work, "sync")
    if got["applied"] < 1 or not any(abs(t["amount"] - 37.5) < 0.001 and t["category"] == "Jedzenie"
                                     for t in got["transactions"]):
        raise SystemExit(f"Komputer nie przyjął wydatku z telefonu: {got}")
    print("KOMPUTER ma wydatek z telefonu (37,50 zł, Jedzenie) ✓")

    # telefon widzi zmianę czekającą na komputer
    tap(find(r"(?m)^\s*Synchronizacja\s*$", timeout=20), 3)
    find(r"Czeka na komputer: 1 zmiana", timeout=30, scroll=True)
    shot("pc_czeka")
    # komputer zapisał nowe dane; telefon wczytuje je SAM po powrocie do aplikacji
    push_snapshot(work, first=False)
    adb("shell", "input", "keyevent", "KEYCODE_HOME")
    time.sleep(8)
    launch()
    find(r"Wszystkie zmiany są na komputerze", timeout=90, scroll=True)
    print("TELEFON wczytał dane z komputera sam (po powrocie do aplikacji), zmiana potwierdzona ✓")
    shot("pc_potwierdzone")
    try:  # zrzut ekranu diagnostyki (do artefaktu)
        tap_text(r"^\s*Wróć\s*$", wait=3)
        tap_text(r"^Więcej", wait=3, pick="lowest")
        tap_text(r"^\s*Diagnostyka", wait=3, scroll=True)
        shot("pc_diagnostyka")
    except SystemExit as e:
        print("(bez zrzutu diagnostyki)", e)
    print("TEST OBIEGU TELEFON ↔ KOMPUTER: OK")


def main() -> None:
    which = sys.argv[3] if len(sys.argv) > 3 else "all"
    if which in ("all", "backup"):
        solo_backup()
    if which in ("all", "pc"):
        pc_sync()


if __name__ == "__main__":
    main()
