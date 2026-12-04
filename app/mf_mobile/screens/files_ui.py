"""Kopia zapasowa w chmurze (Android): dysk wybierasz raz (Dysk Google / OneDrive / inne), potem zapis sam po zmianach."""

from __future__ import annotations

from typing import Any, Callable, List

import flet as ft

from mf_mobile import clouds
from mf_mobile.saved_files import BACKUP
from mf_mobile.store import BACKUP_NAME
from mf_mobile.ui import bold, card, primary_button, section, txt
from src.finance import sync


def files_section(app: Any, password_ok: Callable[[], bool]) -> List[ft.Control]:
    from mf_mobile import connect

    p, files = app.p, app.files
    out: List[ft.Control] = [section(p, "Automatycznie w chmurze — dysk wybierasz raz")]
    if app.web or not files.available:
        out.append(card(p, txt("Na iPhonie (wersja przeglądarkowa) kopię zapisujesz ręcznie przyciskami niżej — "
                               "Udostępnij › Zachowaj w Plikach › Twój dysk (iCloud, Dysk Google, OneDrive).", 13,
                               p.text)))
        return out

    def pick(key: str) -> None:
        if password_ok():
            connect.backup_start(app, key)

    if not files.remembered(BACKUP):
        rows: List[ft.Control] = [
            bold("Gdzie zapisywać kopię?", 15, p.text),
            txt(f"Raz wybierz dysk i folder (np. MatrixFinance). Potem aplikacja sama nadpisuje plik {BACKUP_NAME} "
                "po każdej zmianie — bez pytania o miejsce.", 13, p.muted),
            clouds.buttons(app, pick),
        ]
        if files.error(BACKUP):
            rows.append(txt(f"Błąd: {files.error(BACKUP)}", 12, p.negative))
        out.append(card(p, ft.Column(rows, spacing=10, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)))
        return out

    status: List[ft.Control] = [
        bold("Kopia zapasowa", 14, p.text),
        txt("Obecna lokalizacja:", 12, p.muted),
        bold(files.label(BACKUP), 15, p.accent),
    ]
    if files.error(BACKUP):
        status.append(txt(f"Błąd: {files.error(BACKUP)}", 12, p.negative))
    elif files.last_ok(BACKUP):
        status.append(txt("Ostatni zapis: " + sync.format_stamp(files.last_ok(BACKUP)), 12, p.muted))
    if files.warning(BACKUP):
        status.append(txt(files.warning(BACKUP), 12, p.warning))

    def change(e: Any) -> None:
        if password_ok():
            clouds.choice_dialog(app, "Zmień miejsce kopii", lambda key: connect.backup_start(app, key),
                                 "Wybierz dysk — potem nowy plik albo istniejący plik kopii.")

    status.append(ft.Row([ft.TextButton(content="Zmień miejsce", icon=ft.Icons.DRIVE_FILE_MOVE_OUTLINE,
                                        on_click=change, style=ft.ButtonStyle(color=p.accent)),
                          ft.TextButton(content="Nie używaj", style=ft.ButtonStyle(color=p.muted),
                                        on_click=lambda e: (files.forget(BACKUP), app.render()))],
                         alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True))
    out.append(card(p, ft.Column(status, spacing=4), highlight=True))

    def save_now(e: Any) -> None:
        if not password_ok():
            return
        app.toast("Zapisuję kopię…")
        app.background_sync(upload_only=False, quiet=False, force=True)

    out.append(ft.Row([
        ft.Switch(value=files.auto, active_color=p.accent,
                  on_change=lambda e: (files.set_auto(bool(e.control.value)), app.render())),
        ft.Container(txt("Automatycznie po każdej zmianie", 13, p.text), expand=True)],
        vertical_alignment=ft.CrossAxisAlignment.CENTER))
    if app.sync_status:
        out.append(txt(app.sync_status, 12, p.warning if "błąd" in app.sync_status.lower() else p.muted))
    out.append(primary_button(p, "Zapisz kopię teraz", save_now, ft.Icons.BACKUP_OUTLINED))

    async def check(e: Any) -> None:
        lines = await files.check()
        app.show(ft.AlertDialog(
            bgcolor=p.panel, title=bold("Stan pliku kopii", 17),
            content=ft.Column([txt("• " + line, 13, p.text, selectable=True) for line in lines], tight=True,
                              spacing=8, scroll=ft.ScrollMode.AUTO),
            actions=[ft.TextButton(content="OK", on_click=lambda ev: app.close())]))

    out.append(ft.Row([ft.TextButton(content="Sprawdź plik kopii (diagnostyka)", on_click=check,
                                     icon=ft.Icons.MEDICAL_INFORMATION_OUTLINED, style=ft.ButtonStyle(color=p.muted))],
                      alignment=ft.MainAxisAlignment.END, wrap=True))
    if clouds.chosen(app.store) == clouds.ONEDRIVE or clouds.kind_of(
            app.store.setting("local_files_backup_authority")) == clouds.ONEDRIVE:
        out.append(txt(clouds.CLOUDS[clouds.ONEDRIVE].tip, 12, p.muted))
    return out
