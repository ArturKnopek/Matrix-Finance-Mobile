"""Sekcja „Zapamiętane pliki w OneDrive” (Android): miejsce wybierasz raz, potem zapis sam po zmianach."""

from __future__ import annotations

from typing import Any, Callable, List

import flet as ft

from mf_mobile.saved_files import BACKUP, OPS, SNAPSHOT, FilesError
from mf_mobile.store import BACKUP_NAME
from mf_mobile.ui import bold, card, primary_button, secondary_button, section, txt
from src.finance import sync

TIPS = ("W oknie wyboru otwórz menu (trzy kreski albo „Przeglądaj”) › OneDrive › folder MatrixFinance. Gdyby zapis do "
        "OneDrive nie docierał: w aplikacji OneDrive przy folderze MatrixFinance wybierz „Zawsze zachowuj na tym "
        "urządzeniu” (tryb offline).")


def _row(app: Any, title: str, role: str, choose_label: str, password_ok: Callable[[], bool]) -> ft.Control:
    """Jeden zapamiętany plik: obecna lokalizacja + status albo przycisk „Wybierz (raz)”."""
    p, files = app.p, app.files

    async def choose(e: Any) -> None:
        if not password_ok():
            return
        try:
            ok = await files.choose(role)
        except FilesError as err:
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
        app.toast(f"Zapamiętano: {files.label(role)}.{note}")
        app.background_sync(upload_only=role != SNAPSHOT, quiet=False, force=True)

    if not files.remembered(role):
        return card(p, ft.Column([bold(title, 14, p.text),
                                  secondary_button(p, choose_label, choose, ft.Icons.FOLDER_OPEN_OUTLINED)],
                                 spacing=8, horizontal_alignment=ft.CrossAxisAlignment.STRETCH))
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
    status.append(ft.Row([ft.TextButton(content="Zmień plik / miejsce", on_click=choose,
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
        out.append(txt(f"Wybierz raz, gdzie ma leżeć kopia ({BACKUP_NAME}), np. OneDrive › MatrixFinance. Potem "
                       "aplikacja sama ją nadpisuje po każdej zmianie — bez pytania o miejsce.", 13, p.text))
        out.append(_row(app, "Kopia zapasowa", BACKUP, "Wybierz miejsce kopii (raz)", password_ok))
    else:
        out.append(txt("Wybierz raz oba pliki w OneDrive › MatrixFinance. Potem telefon sam wczytuje dane z komputera "
                       "(przy uruchomieniu) i zapisuje swoje zmiany (po każdej zmianie).", 13, p.text))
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
    out.append(txt(TIPS, 12, p.muted))
    return out
