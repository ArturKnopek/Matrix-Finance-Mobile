"""Sekcja „Zapamiętane pliki w OneDrive” (Android): miejsce wybierasz raz, potem zapis sam po zmianach."""

from __future__ import annotations

from typing import Any, Callable, List

import flet as ft

from mf_mobile.saved_files import BACKUP, OPS, SNAPSHOT, FilesError
from mf_mobile.store import BACKUP_NAME
from mf_mobile.ui import bold, card, primary_button, secondary_button, section, txt
from src.finance import sync

TIPS = ("W oknie wyboru otwórz menu (trzy kreski albo „Przeglądaj”) › OneDrive › folder MatrixFinance. Gdyby zapis do "
        "OneDrive nie docierał albo pliku nie dało się wskazać do zapisu: w aplikacji OneDrive przy folderze "
        "MatrixFinance wybierz „Zawsze zachowuj na tym urządzeniu” (tryb offline).")


def _row(app: Any, title: str, role: str, choose_label: str, password_ok: Callable[[], bool]) -> ft.Control:
    """Jeden zapamiętany plik: obecna lokalizacja + status albo kroki „utwórz / wskaż (raz)”."""
    p, files, store = app.p, app.files, app.store

    def chooser(existing: bool) -> Callable:
        async def choose(e: Any) -> None:
            if not password_ok():
                return
            try:
                ok = await files.choose(role, existing=existing)
            except FilesError as err:
                app.render()
                app.toast(str(err), error=True)
                return
            except Exception as err:
                app.toast(f"Nie udało się wybrać pliku: {err}", error=True)
                return
            if not ok:
                app.toast("Anulowano — nic nie zapamiętano.")
                return
            app.render()
            note = "" if files.persisted(role) else " Uwaga: ten dostawca nie pozwala zapamiętać pliku na stałe."
            app.toast(f"Zapamiętano: {files.label(role)}.{note}" + (" Sprawdzam zapis…" if role != SNAPSHOT else ""))
            app.background_sync(upload_only=role != SNAPSHOT, quiet=False, force=True)
        return choose

    async def create_in_onedrive(e: Any) -> None:
        """Krok 1: utworzenie pliku w OneDrive przez „Udostępnij” (OneDrive nie ma okna „Zapisz jako” dla aplikacji)."""
        from mf_mobile.files import deliver

        if not password_ok():
            return
        try:
            data = store.backup_bytes() if role == BACKUP else store.ops_file()[1]
        except ValueError as err:
            app.toast(str(err), error=True)
            return
        if await deliver(app, files.expected_name(role), data, title="Zapisz w OneDrive › MatrixFinance"):
            app.toast("Gotowe. Teraz krok 2: „Wskaż plik w OneDrive (raz)” i wybierz ten plik.")

    if not files.remembered(role):
        rows: List[ft.Control] = [bold(title, 14, p.text)]
        if role == SNAPSHOT:
            rows.append(secondary_button(p, choose_label, chooser(True), ft.Icons.FOLDER_OPEN_OUTLINED))
        else:
            name = files.expected_name(role)
            rows += [
                txt(f"OneDrive pozwala aplikacjom nadpisywać tylko istniejący plik, dlatego raz: 1) utwórz plik {name} "
                    "w folderze MatrixFinance (pomiń, jeśli już tam jest), 2) wskaż go.", 12, p.muted),
                secondary_button(p, "1. Utwórz plik w OneDrive (Udostępnij)", create_in_onedrive, ft.Icons.SHARE),
                secondary_button(p, "2. Wskaż plik w OneDrive (raz)", chooser(True), ft.Icons.FOLDER_OPEN_OUTLINED),
                ft.Row([ft.TextButton(content="Nowy plik w innym miejscu (pamięć telefonu, Dysk Google)…",
                                      on_click=chooser(False), style=ft.ButtonStyle(color=p.muted))],
                       alignment=ft.MainAxisAlignment.END, wrap=True),
            ]
        if files.error(role):
            rows.append(txt(f"Błąd: {files.error(role)}", 12, p.negative))
        return card(p, ft.Column(rows, spacing=8, horizontal_alignment=ft.CrossAxisAlignment.STRETCH))
    status: List[ft.Control] = [
        bold(title, 14, p.text),
        txt("Obecna lokalizacja:", 12, p.muted),
        bold(files.label(role), 15, p.accent),
    ]
    if files.error(role):
        status.append(txt(f"Błąd: {files.error(role)}", 12, p.negative))
    elif files.last_ok(role):
        status.append(txt(("Ostatni odczyt: " if role == SNAPSHOT else "Ostatni zapis: ")
                          + sync.format_stamp(files.last_ok(role)), 12, p.muted))
    if files.warning(role):
        status.append(txt(files.warning(role), 12, p.warning))
    status.append(ft.Row([ft.TextButton(content="Wskaż inny plik", on_click=chooser(True),
                                        style=ft.ButtonStyle(color=p.accent)),
                          ft.TextButton(content="Nie używaj", style=ft.ButtonStyle(color=p.muted),
                                        on_click=lambda e: (files.forget(role), app.render()))],
                         alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True))
    return card(p, ft.Column(status, spacing=4), highlight=True)


def files_section(app: Any, password_ok: Callable[[], bool]) -> List[ft.Control]:
    p, store, files = app.p, app.store, app.files
    solo = store.is_solo
    out: List[ft.Control] = [section(p, "Automatycznie w OneDrive — miejsce wybierasz raz")]
    if app.web or not files.available:
        out.append(card(p, txt("Na iPhonie (wersja przeglądarkowa) pliki zapisujesz ręcznie przyciskami niżej — "
                               "Udostępnij › Zachowaj w Plikach › OneDrive.", 13, p.text)))
        return out

    def sync_click(e: Any) -> None:
        if not password_ok():
            return
        app.toast("Zapisuję kopię…" if solo else "Synchronizuję…")
        app.background_sync(upload_only=False, quiet=False, force=True)

    if solo:
        out.append(txt(f"Raz wskaż plik kopii ({BACKUP_NAME}) w OneDrive › MatrixFinance. Potem aplikacja sama go "
                       "nadpisuje po każdej zmianie — bez pytania o miejsce.", 13, p.text))
        out.append(_row(app, "Kopia zapasowa", BACKUP, "Wybierz miejsce kopii (raz)", password_ok))
    else:
        out.append(txt("Raz wskaż oba pliki w OneDrive › MatrixFinance. Potem telefon sam wczytuje dane z komputera "
                       "(przy uruchomieniu) i zapisuje swoje zmiany do pliku zmian (po każdej zmianie).", 13, p.text))
        out.append(_row(app, f"Dane z komputera ({sync.SNAPSHOT_FILE})", SNAPSHOT, "Wybierz plik z komputera (raz)",
                        password_ok))
        out.append(_row(app, f"Zmiany z telefonu ({sync.ops_file_name()})", OPS, "Wybierz miejsce pliku zmian (raz)",
                        password_ok))
    if files.configured:
        out.append(ft.Row([
            ft.Switch(value=files.auto, active_color=p.accent,
                      on_change=lambda e: (files.set_auto(bool(e.control.value)), app.render())),
            ft.Container(txt("Automatycznie po każdej zmianie" + ("" if solo else " i przy uruchomieniu"), 13,
                             p.text), expand=True)], vertical_alignment=ft.CrossAxisAlignment.CENTER))
        if app.sync_status:
            out.append(txt(app.sync_status, 12, p.warning if "błąd" in app.sync_status.lower() else p.muted))
        out.append(primary_button(p, "Zapisz kopię teraz" if solo else "Synchronizuj teraz", sync_click,
                                  ft.Icons.BACKUP_OUTLINED if solo else ft.Icons.SYNC))
    if files.configured:
        async def check(e: Any) -> None:
            lines = await files.check()
            app.show(ft.AlertDialog(
                bgcolor=p.panel, title=bold("Stan plików w OneDrive", 17),
                content=ft.Column([txt("• " + line, 13, p.text, selectable=True) for line in lines], tight=True,
                                  spacing=8, scroll=ft.ScrollMode.AUTO),
                actions=[ft.TextButton(content="OK", on_click=lambda ev: app.close())]))

        out.append(ft.Row([ft.TextButton(content="Sprawdź pliki w OneDrive (diagnostyka)", on_click=check,
                                         icon=ft.Icons.MEDICAL_INFORMATION_OUTLINED,
                                         style=ft.ButtonStyle(color=p.muted))], alignment=ft.MainAxisAlignment.END,
                          wrap=True))
    out.append(txt(TIPS, 12, p.muted))
    return out
