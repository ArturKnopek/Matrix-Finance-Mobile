"""Synchronizacja z komputerem przez pliki w chmurze.

Android: jeden przycisk — „Wskaż folder na Dysku Google”, potem „Synchronizuj teraz” (reszta dzieje się sama).
iPhone (przeglądarka): ręcznie — „Pobierz dane” (wybór pliku) i „Wyślij zmiany” (Udostępnij)."""

from __future__ import annotations

from typing import Any, List

import flet as ft

from mf_mobile.store import plural
from mf_mobile.ui import banner, bold, card, field, primary_button, secondary_button, section, txt
from src.finance import sync

WAIT_HINT_MIN = 10  # min — po tym czasie bez potwierdzenia komputera pokazujemy, co sprawdzić


def _status_card(app: Any) -> ft.Control:
    p, store = app.p, app.store
    pending = store.pending()
    status: List[ft.Control] = []
    if store.is_demo:
        status.append(txt("Tryb danych przykładowych — po pobraniu danych z komputera zostaną zastąpione.", 13,
                          p.warning))
    elif store.snapshot_at:
        status.append(ft.Row([ft.Icon(ft.Icons.COMPUTER, color=p.accent, size=20),
                              txt(f"Dane z komputera: {sync.format_stamp(store.snapshot_at)}", 14, p.text)]))
    else:
        status.append(txt("Jeszcze nie pobrano danych z komputera.", 13, p.muted))
    status.append(ft.Row([ft.Icon(ft.Icons.CLOUD_UPLOAD_OUTLINED, color=p.warning if pending else p.muted, size=20),
                          txt(f"Czeka na komputer: {plural(len(pending), 'zmiana', 'zmiany', 'zmian')}" if pending
                              else "Wszystkie zmiany są na komputerze", 14, p.text)]))
    sent_at = store.setting("local_ops_sent_at")
    if pending and sent_at:
        status.append(txt(f"Plik zmian zapisany: {sync.format_stamp(sent_at)} — zmiany znikną z listy, gdy komputer "
                          "je potwierdzi (w nowym pliku z danymi).", 12, p.muted))
    return card(p, ft.Column(status, spacing=10), highlight=True)


def _waiting_too_long(store: Any) -> bool:
    """Zmiany zapisane dawno temu, a komputer nie przysłał nowszych danych — warto sprawdzić komputer."""
    from datetime import datetime, timedelta

    sent_at = store.setting("local_ops_sent_at")
    if not store.pending() or not sent_at:
        return False
    try:
        sent = datetime.fromisoformat(sent_at[:19])
    except ValueError:
        return False
    return datetime.now() - sent > timedelta(minutes=WAIT_HINT_MIN)


def _android(app: Any, password: Any, save_password: Any) -> List[ft.Control]:
    """Android: jeden przycisk — wskazanie folderu (raz), potem „Synchronizuj teraz”."""
    from mf_mobile import connect
    from mf_mobile.saved_files import OPS, SNAPSHOT

    p, store, files = app.p, app.store, app.files
    pending = store.pending()
    out: List[ft.Control] = [_status_card(app), password]

    def begin(change: bool) -> Any:
        def handler(e: Any) -> None:
            if save_password():
                connect.start(app, change=change)
        return handler

    if not files.connected:
        out.append(card(p, ft.Column([
            bold("Połącz z komputerem przez Dysk Google", 15, p.text),
            txt("Raz wskaż folder synchronizacji na Dysku Google (ten sam, którego używa program na komputerze). "
                "Potem telefon sam zapisuje swoje zmiany i wczytuje dane z komputera.", 13, p.muted),
            primary_button(p, "Wskaż folder na Dysku Google", begin(False), ft.Icons.ADD_TO_DRIVE),
        ], spacing=10, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)))
        if files.remembered(SNAPSHOT) or files.remembered(OPS):
            out.append(txt("Połączenie jest niepełne — dotknij przycisku powyżej, żeby je dokończyć.", 12, p.warning))
    else:
        def sync_now(e: Any) -> None:
            if not save_password():
                return
            from mf_mobile import diag

            diag.log(store, "przycisk „Synchronizuj teraz”")
            app.toast("Synchronizuję…")
            app.background_sync(upload_only=False, quiet=False, force=True)

        place = files.place() or "Dysk Google"
        rows: List[ft.Control] = [
            ft.Row([ft.Icon(ft.Icons.FOLDER_SHARED_OUTLINED, color=p.accent, size=20),
                    bold(f"Folder: {place}", 15, p.text, expand=True)]),
            txt(f"Dane z komputera: {files.label(SNAPSHOT)}", 12, p.muted),
            txt(f"Zmiany z telefonu: {files.label(OPS)}", 12, p.muted),
        ]
        if not connect.same_place(app):
            rows.append(txt("Plik zmian jest w innym miejscu niż dane z komputera — komputer go nie zobaczy. "
                            "Dotknij „Zmień folder”.", 12, p.negative))
        for role in (SNAPSHOT, OPS):
            if files.error(role):
                rows.append(txt(f"Błąd: {files.error(role)}", 12, p.negative))
            if files.warning(role):
                rows.append(txt(files.warning(role), 12, p.warning))
        last = store.setting("local_files_last")
        if last:
            rows.append(txt(f"Ostatnia synchronizacja: {sync.format_stamp(last)}", 12, p.muted))
        if app.sync_status:
            rows.append(txt(app.sync_status, 12, p.warning if "błąd" in app.sync_status.lower() else p.muted))
        rows.append(primary_button(p, "Synchronizuj teraz", sync_now, ft.Icons.SYNC))
        rows.append(ft.Row([
            ft.Switch(value=files.auto, active_color=p.accent,
                      on_change=lambda e: (files.set_auto(bool(e.control.value)), app.render())),
            ft.Container(txt("Automatycznie: po każdej zmianie, przy otwarciu aplikacji i co 2 minuty", 13, p.text),
                         expand=True)], vertical_alignment=ft.CrossAxisAlignment.CENTER))
        if not files.auto:
            rows.append(txt("Automatyczna synchronizacja wyłączona — zmiany trafią na komputer po „Synchronizuj "
                            "teraz”.", 12, p.warning))

        def disconnect(e: Any) -> None:
            def go() -> None:
                files.forget(SNAPSHOT)
                files.forget(OPS)
                app.render()
            app.confirm("Rozłączyć?", "Telefon przestanie zapisywać i wczytywać pliki na Dysku Google. Dane w "
                        "telefonie i na komputerze zostają.", go, yes="Rozłącz")

        rows.append(ft.Row([
            ft.TextButton(content="Zmień folder", icon=ft.Icons.DRIVE_FILE_MOVE_OUTLINE, on_click=begin(True),
                          style=ft.ButtonStyle(color=p.accent)),
            ft.TextButton(content="Rozłącz", on_click=disconnect, style=ft.ButtonStyle(color=p.muted)),
        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True))
        out.append(card(p, ft.Column(rows, spacing=8, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)))
        if _waiting_too_long(store):
            out.append(card(p, ft.Column([
                bold("Komputer jeszcze nie potwierdził zmian", 13, p.warning),
                txt("Na komputerze sprawdź: program Matrix Finance jest uruchomiony i zalogowany; Ustawienia › "
                    "Synchronizacja z telefonem › folder to ten sam folder na Dysku Google (np. G:\\Mój dysk\\"
                    "MatrixFinance) i to samo hasło; Dysk Google na komputerze jest zsynchronizowany (ikona w "
                    "zasobniku). Szczegóły: Ustawienia › Diagnostyka.", 12, p.text),
            ], spacing=4)))
    if pending:
        out.append(section(p, "Zmiany czekające na komputer"))
        out.append(card(p, ft.Column([txt("• " + sync.describe_op(op), 13, p.text) for op in pending[:30]],
                                     spacing=6)))
    out.append(ft.Row([ft.TextButton(content="Diagnostyka (dziennik synchronizacji)",
                                     icon=ft.Icons.MEDICAL_INFORMATION_OUTLINED,
                                     on_click=lambda e: app.open_subpage("diag"),
                                     style=ft.ButtonStyle(color=p.muted))], alignment=ft.MainAxisAlignment.END))
    out.append(section(p, "Jak to działa"))
    steps = [
        "Na komputerze zainstaluj „Dysk Google na komputer” (Google Drive for desktop) i w Matrix Finance (2.3.9 lub "
        "nowszy): Ustawienia › Synchronizacja z telefonem › folder na Dysku Google (np. G:\\Mój dysk\\MatrixFinance) "
        "i hasło. Program zapisze tam plik MatrixFinance.mfsync.",
        "Na telefonie: aplikacja Dysk Google zalogowana na to samo konto. Wpisz tu to samo hasło i dotknij "
        "„Wskaż folder na Dysku Google” — wskaż plik MatrixFinance.mfsync, potem zapisz plik zmian w tym samym "
        "folderze.",
        "Gotowe: telefon zapisuje swoje zmiany po każdej zmianie, a dane z komputera wczytuje przy otwarciu "
        "aplikacji i co 2 minuty. Komputer dopisuje zmiany z telefonu co 2 minuty (i po Ctrl+Y).",
    ]
    out.append(card(p, ft.Column([ft.Row([bold(f"{i}.", 14, p.accent), txt(s_, 13, p.text, expand=True)],
                                          vertical_alignment=ft.CrossAxisAlignment.START)
                                  for i, s_ in enumerate(steps, 1)], spacing=10)))
    out.append(banner(p, ft.Icons.LOCK_OUTLINE, "Pliki są szyfrowane hasłem synchronizacji (AES). Bez hasła nikt "
                      "nie odczyta Twoich danych z Dysku Google.", p.accent_dim))
    return out


def build(app: Any) -> List[ft.Control]:
    p, store = app.p, app.store
    pending = store.pending()
    out: List[ft.Control] = []

    status: List[ft.Control] = []
    if store.is_demo:
        status.append(txt("Tryb danych przykładowych — po pobraniu danych z komputera zostaną zastąpione.", 13,
                          p.warning))
    elif store.snapshot_at:
        status.append(ft.Row([ft.Icon(ft.Icons.COMPUTER, color=p.accent, size=20),
                              txt(f"Dane z komputera: {sync.format_stamp(store.snapshot_at)}", 14, p.text)]))
    else:
        status.append(txt("Jeszcze nie pobrano danych z komputera.", 13, p.muted))
    status.append(ft.Row([ft.Icon(ft.Icons.CLOUD_UPLOAD_OUTLINED, color=p.warning if pending else p.muted, size=20),
                          txt(f"Do wysłania: {plural(len(pending), 'zmiana', 'zmiany', 'zmian')}" if pending
                              else "Brak zmian do wysłania", 14,
                              p.text)]))
    sent_at = store.setting("local_ops_sent_at")
    if pending and sent_at:
        status.append(txt(f"Ostatnio zapisano plik zmian: {sync.format_stamp(sent_at)} — zmiany znikną z listy, gdy "
                          "komputer je potwierdzi (po pobraniu nowych danych).", 12, p.muted))
    out.append(card(p, ft.Column(status, spacing=10), highlight=True))

    password = field(p, "Hasło synchronizacji", store.password, password=True, can_reveal_password=True,
                     helper="to samo co na komputerze (Ustawienia › Synchronizacja)")

    def save_password(e: Any = None) -> bool:
        if len(password.value or "") < 6:
            password.error = "Hasło ma co najmniej 6 znaków"
            password.update()
            return False
        store.set_password(password.value)
        return True

    async def download(e: Any) -> None:
        if not save_password():
            return
        files = await app.picker.pick_files(dialog_title="Wybierz MatrixFinance.mfsync (OneDrive › MatrixFinance)",
                                            with_data=True)
        if not files:
            return
        f = files[0]
        if not f.name.endswith(".mfsync"):
            app.toast("To nie jest plik synchronizacji (MatrixFinance.mfsync).", error=True)
            return
        data = f.bytes
        if data is None and f.path:
            with open(f.path, "rb") as fh:
                data = fh.read()
        if not data:
            app.toast("Nie udało się odczytać pliku.", error=True)
            return
        try:
            result = store.import_snapshot(data, password.value)
        except sync.SyncError as err:
            app.toast(str(err), error=True)
            return
        app.subpage = "sync"
        app.render()
        msg = f"Pobrano dane z {sync.format_stamp(result.created_at)}."
        if result.confirmed:
            msg += f" Potwierdzone przez komputer: {result.confirmed}."
        if result.replayed:
            msg += f" Nadal do wysłania: {result.replayed}."
        app.toast(msg)
        if result.rejected or result.failed:
            app.show(ft.AlertDialog(
                title=bold("Część zmian nie została przyjęta", 17),
                content=ft.Column([txt(x, 13, p.text) for x in (result.rejected + result.failed)[:10]], tight=True,
                                  scroll=ft.ScrollMode.AUTO),
                actions=[ft.TextButton(content="OK", on_click=lambda ev: app.close())], bgcolor=p.panel))

    def prepare_upload() -> Any:
        if not store.pending():
            app.toast("Brak zmian do wysłania.")
            return None
        if not save_password():
            return None
        return store.ops_file()

    async def upload(e: Any) -> None:
        """Udostępnij → OneDrive → folder MatrixFinance (zapis bezpośrednio w chmurze, nie w pamięci telefonu)."""
        prepared = prepare_upload()
        if not prepared:
            return
        name, data = prepared
        try:
            result = await app.share.share_files(
                [ft.ShareFile.from_bytes(data, mime_type="application/octet-stream", name=name)],
                title="Wyślij do OneDrive › MatrixFinance", subject=name)
        except Exception as err:
            app.toast(f"Nie udało się otworzyć „Udostępnij”: {err}", error=True)
            return
        status = getattr(getattr(result, "status", None), "value", "unavailable")
        if status == "dismissed":
            app.toast("Anulowano — zmiany czekają dalej.")
            return
        store.mark_sent()
        app.render()
        app.toast("Wysłano. Komputer dopisze zmiany przy najbliższej synchronizacji.")

    async def save_elsewhere(e: Any) -> None:
        """Zapasowo: zapis pliku w wybranym miejscu (np. inna chmura lub menedżer plików)."""
        prepared = prepare_upload()
        if not prepared:
            return
        name, data = prepared
        try:
            path = await app.picker.save_file(dialog_title="Zapisz plik zmian", file_name=name, src_bytes=data)
        except Exception as err:
            app.toast(f"Nie udało się zapisać pliku: {err}", error=True)
            return
        if path is None and not app.page.web:
            return
        store.mark_sent()
        app.render()
        app.toast("Zapisano plik. Pamiętaj, żeby trafił do folderu MatrixFinance w OneDrive.")

    if app.files.available and not app.web:  # Android: jeden przycisk, bez ręcznej wysyłki
        return _android(app, password, save_password)
    out.append(password)
    out.append(section(p, "Ręcznie — wybór pliku / Udostępnij"))
    out.append(secondary_button(p, "Pobierz dane z OneDrive (wybierz plik)", download, ft.Icons.CLOUD_DOWNLOAD_OUTLINED))
    out.append(secondary_button(p, f"Wyślij zmiany do OneDrive ({len(pending)})", upload,
                                ft.Icons.CLOUD_UPLOAD_OUTLINED))
    out.append(ft.Row([ft.TextButton(content="Zapisz plik zmian w innym miejscu…", on_click=save_elsewhere,
                                     style=ft.ButtonStyle(color=p.muted))], alignment=ft.MainAxisAlignment.END))
    if pending:
        out.append(section(p, "Zmiany czekające na wysłanie"))
        out.append(card(p, ft.Column([txt("• " + sync.describe_op(op), 13, p.text) for op in pending[:30]],
                                     spacing=6)))

    out.append(section(p, "Jak to działa"))
    steps = [
        "Na komputerze (Matrix Finance 2.3.1 lub nowszy): Ustawienia (9) › Synchronizacja z telefonem › folder "
        "w OneDrive i hasło.",
        "Na telefonie zainstaluj aplikację OneDrive i zaloguj się na to samo konto. Wpisz tu to samo hasło.",
        "iPhone: „Pobierz dane z OneDrive” (wybierz plik) i „Wyślij zmiany do OneDrive” (Udostępnij › OneDrive › "
        "MatrixFinance). Na Androidzie synchronizacja działa sama (jeden przycisk).",
        "Komputer dopisze zmiany automatycznie (po zalogowaniu, co 2 minuty, Ctrl+Y). Każda zmiana trafia na "
        "komputer tylko raz — nawet gdy plik zapiszesz kilka razy.",
    ]
    out.append(card(p, ft.Column([ft.Row([bold(f"{i}.", 14, p.accent), txt(s, 13, p.text, expand=True)],
                                          vertical_alignment=ft.CrossAxisAlignment.START)
                                  for i, s in enumerate(steps, 1)], spacing=10)))
    out.append(card(p, ft.Column([
        bold("Nie widzisz OneDrive przy pobieraniu?", 13, p.warning),
        txt("Otwórz aplikację OneDrive › MatrixFinance › przy pliku MatrixFinance.mfsync „Więcej” (trzy kropki) › „Pobierz” (zapisze się "
            "w Pobranych), a potem w Matrix Finance wybierz go z folderu Pobrane.", 12, p.text),
    ], spacing=4)))
    out.append(banner(p, ft.Icons.LOCK_OUTLINE, "Pliki są szyfrowane hasłem synchronizacji (AES). Bez hasła nikt "
                      "nie odczyta Twoich danych z OneDrive.", p.accent_dim))
    return out
