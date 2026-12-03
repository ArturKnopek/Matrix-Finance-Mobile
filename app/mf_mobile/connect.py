"""
Połączenie z programem na komputerze JEDNYM przyciskiem (Android): folder na Dysku Google → „Synchronizuj teraz”.

Dysk Google na Androidzie pozwala aplikacjom wskazywać pliki (nie całe foldery), dlatego przycisk prowadzi
przez dwa systemowe okna:
  1. „Otwórz” — plik MatrixFinance.mfsync, który zapisuje program na komputerze (wskazuje folder synchronizacji);
     od razu jest wczytywany, co sprawdza też hasło,
  2. „Zapisz” — plik zmian telefonu (telefon-XXXXXX.mfops) w TYM SAMYM folderze (okno startuje w folderze pliku
     z kroku 1); od razu zapis próbny.
Potem wszystko dzieje się samo: po każdej zmianie, przy otwarciu aplikacji, po powrocie do niej i co 2 minuty.
Każdy krok trafia do dziennika diagnostyki (Ustawienia › Diagnostyka).
"""

from __future__ import annotations

from typing import Any, Callable, List, Optional, Tuple

import flet as ft

from mf_mobile import diag
from mf_mobile.saved_files import OPS, SNAPSHOT, FilesError, provider_label
from mf_mobile.ui import bold, txt
from src.finance import sync

PLACE = "Dysk Google"


def _authority(app: Any, role: str) -> str:
    return app.store.setting(f"local_files_{role}_authority")


def same_place(app: Any) -> bool:
    """Czy dane z komputera i plik zmian telefonu są u tego samego dostawcy (np. oba na Dysku Google)."""
    a, b = _authority(app, SNAPSHOT), _authority(app, OPS)
    return not a or not b or a == b


def _dialog(app: Any, title: str, lines: List[str], action: Tuple[str, Callable],
            extra: Optional[Tuple[str, Callable]] = None) -> None:
    p = app.p

    def run(fn: Callable) -> Callable:
        def handler(e: Any) -> None:
            app.close()
            app.page.run_task(fn, app)
        return handler

    actions: List[ft.Control] = []
    if extra:
        actions.append(ft.TextButton(content=extra[0], on_click=run(extra[1]), style=ft.ButtonStyle(color=p.muted)))
    actions += [ft.TextButton(content="Anuluj", on_click=lambda e: app.close(), style=ft.ButtonStyle(color=p.muted)),
                ft.FilledButton(content=action[0], on_click=run(action[1]), bgcolor=p.accent, color=p.on_accent)]
    app.show(ft.AlertDialog(
        bgcolor=p.panel, title=bold(title, 17),
        content=ft.Column([txt(x, 13, p.text) for x in lines], tight=True, spacing=8, scroll=ft.ScrollMode.AUTO),
        actions=actions, actions_alignment=ft.MainAxisAlignment.END))


def start(app: Any, change: bool = False) -> None:
    """Przycisk „Wskaż folder na Dysku Google” / „Zmień folder”."""
    store = app.store
    if len(store.password or "") < 6:
        app.toast("Najpierw wpisz hasło synchronizacji (to samo co na komputerze, min. 6 znaków).", error=True)
        return
    app.view_state["connect_change"] = change
    diag.log(store, "łączenie: start" + (" (zmiana folderu)" if change else ""))
    _dialog(app, "Krok 1 z 2 — plik z komputera", [
        f"Wskaż plik {sync.SNAPSHOT_FILE} w folderze synchronizacji na {PLACE} (ten folder program na komputerze "
        "ma w Ustawieniach › Synchronizacja z telefonem).",
        "W oknie: menu (trzy kreski) › Dysk Google › folder MatrixFinance › dotknij plik.",
    ], ("Wskaż plik", step1))


async def step1(app: Any) -> bool:
    """Krok 1: plik z danymi komputera + od razu odczyt (sprawdza hasło)."""
    files, store = app.files, app.store
    try:
        if not await files.choose(SNAPSHOT):
            app.toast("Anulowano — nic nie zmieniono.")
            return False
    except FilesError as e:
        app.render()
        app.toast(str(e), error=True)
        return False
    except Exception as e:
        diag.log(store, f"łączenie: okno wyboru — błąd {e}")
        app.toast(f"Nie udało się otworzyć okna wyboru: {e}", error=True)
        return False
    try:
        report = await files.pull(force=True)
    except sync.SyncError as e:
        app.render()
        app.toast(f"Nie wczytano danych z komputera: {e}. Sprawdź hasło synchronizacji (takie jak na komputerze) "
                  "i dotknij „Synchronizuj teraz”.", error=True)
        return False
    except FilesError as e:
        app.render()
        app.toast(str(e), error=True)
        return False
    if report.downloaded:
        app.sync_status = f"Wczytano dane z komputera z {sync.format_stamp(report.snapshot_at)}"
    change = bool(app.view_state.pop("connect_change", False))
    if not change and _authority(app, OPS) == _authority(app, SNAPSHOT) and await files.usable(OPS):
        diag.log(store, "łączenie: plik zmian z poprzedniego połączenia nadal działa — bez kroku 2")
        return await finish(app)
    app.render()
    _dialog(app, "Krok 2 z 2 — plik zmian telefonu", [
        f"Zapisz plik {sync.ops_file_name()} w TYM SAMYM folderze co {sync.SNAPSHOT_FILE} "
        f"({provider_label(_authority(app, SNAPSHOT)) or PLACE} › MatrixFinance) — tam program na komputerze "
        "odbiera zmiany z telefonu.",
        "Okno otworzy się w tym folderze (jeśli nie — przejdź do niego) — dotknij „Zapisz”.",
    ], ("Zapisz plik zmian", step2), ("Plik już tam jest — wskaż go", step2_existing))
    return True


async def step2(app: Any, existing: bool = False) -> bool:
    """Krok 2: plik zmian telefonu obok pliku z komputera + zapis próbny."""
    files, store = app.files, app.store
    try:
        ok = await files.choose(OPS, existing=existing, initial_uri=files.uri(SNAPSHOT) or None)
    except FilesError as e:
        app.render()
        app.toast(str(e), error=True)
        return False
    except Exception as e:
        diag.log(store, f"łączenie: okno zapisu — błąd {e}")
        app.toast(f"Nie udało się otworzyć okna: {e}", error=True)
        return False
    if not ok:
        app.render()
        app.toast("Anulowano — bez pliku zmian telefon tylko wczytuje dane z komputera.", error=True)
        return False
    return await finish(app)


async def step2_existing(app: Any) -> bool:
    return await step2(app, existing=True)


async def finish(app: Any) -> bool:
    """Zapis próbny pliku zmian i odczyt danych z komputera; włącza automatyczną synchronizację."""
    files, store = app.files, app.store
    files.set_auto(True)
    try:
        report = await files.sync(force=True)
    except (FilesError, sync.SyncError) as e:
        app.render()
        app.toast(str(e), error=True)
        return False
    app.sync_status = report.text().capitalize()
    place = files.place() or PLACE
    diag.log(store, f"łączenie: gotowe ({place}); {report.text()}")
    app.render()
    if not same_place(app):
        app.toast("Uwaga: plik zmian jest w innym miejscu niż dane z komputera — komputer go nie zobaczy. "
                  "Użyj „Zmień folder”.", error=True)
    else:
        app.toast(f"Połączono ({place}). Synchronizacja działa sama: po każdej zmianie, przy otwarciu aplikacji "
                  "i co 2 minuty.")
    return True
