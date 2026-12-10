"""Synchronizacja z komputerem przez pliki w chmurze.

Android: wybór dysku (Dysk Google / OneDrive / inne miejsce) raz, potem „Synchronizuj teraz” (reszta dzieje się sama).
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
        status.append(txt(f"Zmiany wysłane: {sync.format_stamp(sent_at)} — znikną z listy, gdy komputer je "
                          "potwierdzi (w nowym pliku z danymi).", 12, p.muted))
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
    from mf_mobile import clouds, connect
    from mf_mobile.saved_files import OPS, SNAPSHOT

    p, store, files = app.p, app.store, app.files
    pending = store.pending()
    out: List[ft.Control] = [_status_card(app), password]

    def begin(cloud: str, change: bool = False) -> None:
        if save_password():
            connect.start(app, cloud, change=change)

    if not files.connected:
        out.append(card(p, ft.Column([
            bold("Połącz z komputerem — wybierz dysk", 15, p.text),
            txt("Dysk, na którym program na komputerze zapisuje dane (Ustawienia › Synchronizacja z telefonem) — "
                "ten sam folder. Wskazujesz go raz, potem telefon sam zapisuje swoje zmiany i wczytuje dane z "
                "komputera.", 13, p.muted),
            clouds.buttons(app, begin),
        ], spacing=10, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)))
        if files.remembered(SNAPSHOT) or files.remembered(OPS):
            out.append(txt("Połączenie jest niepełne — wybierz dysk powyżej, żeby je dokończyć.", 12, p.warning))
    else:
        def sync_now(e: Any) -> None:
            if not save_password():
                return
            from mf_mobile import diag

            diag.log(store, "przycisk „Synchronizuj teraz”")
            app.toast("Synchronizuję…")
            app.background_sync(upload_only=False, quiet=False, force=True)

        place = files.place() or clouds.CLOUDS[clouds.chosen(store)].name
        rows: List[ft.Control] = [
            ft.Row([ft.Icon(ft.Icons.FOLDER_SHARED_OUTLINED, color=p.accent, size=20),
                    bold(f"Folder: {place}", 15, p.text, expand=True)]),
            txt(f"Dane z komputera: {files.label(SNAPSHOT)}", 12, p.muted),
            txt(f"Zmiany z telefonu: przyciskiem „Wyślij zmiany” (Udostępnij › {place} › MatrixFinance)"
                if files.share_mode else f"Zmiany z telefonu: {files.label(OPS)}", 12, p.muted),
        ]
        if not connect.same_place(app):
            rows.append(txt("Plik zmian jest w innym miejscu niż dane z komputera — komputer go nie zobaczy. "
                            "Dotknij „Zmień dysk / folder”.", 12, p.negative))
        for role in (SNAPSHOT, OPS):
            if files.error(role):
                rows.append(txt(f"Błąd: {files.error(role)}", 12, p.negative))
            if files.warning(role):
                rows.append(txt(files.warning(role), 12, p.warning))
        if files.error(OPS):
            rows.append(ft.Row([ft.TextButton(
                content="Utwórz plik zmian ponownie", icon=ft.Icons.NOTE_ADD_OUTLINED,
                on_click=lambda e: connect.recreate_ops(app) if save_password() else None,
                style=ft.ButtonStyle(color=p.accent))], alignment=ft.MainAxisAlignment.CENTER, wrap=True))
        last = store.setting("local_files_last")
        if last:
            rows.append(txt(f"Ostatnia synchronizacja: {sync.format_stamp(last)}", 12, p.muted))
        cloud = files.cloud_modified(SNAPSHOT)
        if cloud:
            rows.append(txt(f"Plik z komputera w telefonie ({place}): zmieniony {cloud}. Jeśli komputer zapisał "
                            f"później, aplikacja {place} jeszcze nie pobrała nowej wersji — dotknij „Pobierz świeży "
                            "plik z komputera”.", 12, p.muted))
        if app.sync_status:
            rows.append(txt(app.sync_status, 12, p.warning if "błąd" in app.sync_status.lower() else p.muted))
        if files.share_mode:
            rows.append(txt(f"{place} w telefonie daje innym aplikacjom pliki tylko do odczytu — dane z komputera "
                            "wczytują się same, a zmiany z telefonu wysyłasz przyciskiem poniżej.", 12, p.muted))
            if pending:
                rows.append(primary_button(p, f"Wyślij zmiany na komputer ({len(pending)})",
                                           lambda e: app.page.run_task(connect.send_by_share, app),
                                           ft.Icons.CLOUD_UPLOAD_OUTLINED))
            rows.append(secondary_button(p, "Synchronizuj teraz (wczytaj dane z komputera)", sync_now, ft.Icons.SYNC))
        else:
            rows.append(primary_button(p, "Synchronizuj teraz", sync_now, ft.Icons.SYNC))

        def fresh(e: Any) -> None:
            if save_password():
                connect.refresh_start(app)

        rows.append(ft.Row([ft.TextButton(content="Pobierz świeży plik z komputera", icon=ft.Icons.REFRESH,
                                          on_click=fresh, style=ft.ButtonStyle(color=p.accent))],
                           alignment=ft.MainAxisAlignment.CENTER, wrap=True))
        if clouds.kind_of(store.setting(f"local_files_{SNAPSHOT}_authority")) == clouds.ONEDRIVE:
            rows.append(txt(clouds.CLOUDS[clouds.ONEDRIVE].tip, 12, p.muted))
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
            app.confirm("Rozłączyć?", f"Telefon przestanie zapisywać i wczytywać pliki ({place}). Dane w "
                        "telefonie i na komputerze zostają.", go, yes="Rozłącz")

        def change(e: Any) -> None:
            if save_password():
                clouds.choice_dialog(app, "Zmień dysk / folder", lambda key: begin(key, change=True),
                                     "Ten sam dysk i folder, którego używa program na komputerze.")

        rows.append(ft.Row([
            ft.TextButton(content="Zmień dysk / folder", icon=ft.Icons.DRIVE_FILE_MOVE_OUTLINE, on_click=change,
                          style=ft.ButtonStyle(color=p.accent)),
            ft.TextButton(content="Rozłącz", on_click=disconnect, style=ft.ButtonStyle(color=p.muted)),
        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True))
        out.append(card(p, ft.Column(rows, spacing=8, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)))
        if _waiting_too_long(store):
            out.append(card(p, ft.Column([
                bold("Komputer jeszcze nie potwierdził zmian", 13, p.warning),
                txt("Na komputerze sprawdź: program Matrix Finance jest uruchomiony i zalogowany; Ustawienia › "
                    f"Synchronizacja z telefonem › ten sam dysk ({files.place() or 'chmura'}) i folder oraz to samo "
                    "hasło; program dysku na komputerze jest zsynchronizowany (ikona w zasobniku). Szczegóły: "
                    "Ustawienia › Diagnostyka.", 12, p.text),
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
        "Na komputerze: program dysku (np. „Dysk Google na komputer” albo OneDrive) i w Matrix Finance (2.3.10 lub "
        "nowszy): Ustawienia › Synchronizacja z telefonem › przycisk dysku (Dysk Google / OneDrive / Inny folder) "
        "i hasło. Program zapisze tam plik MatrixFinance.mfsync.",
        "Na telefonie: aplikacja tego samego dysku zalogowana na to samo konto. Wpisz tu to samo hasło i wybierz "
        "TEN SAM dysk — wskaż plik MatrixFinance.mfsync, potem plik zmian w tym samym folderze (okno „Zapisz”). "
        "OneDrive (nowa aplikacja daje pliki tylko do odczytu): tylko plik z komputera, a zmiany z telefonu "
        "wysyłasz przyciskiem „Wyślij zmiany” (Udostępnij › OneDrive › MatrixFinance › Prześlij).",
        "Gotowe: telefon zapisuje swoje zmiany po każdej zmianie, a dane z komputera wczytuje przy otwarciu "
        "aplikacji i co 2 minuty. Komputer dopisuje zmiany z telefonu co 2 minuty (i po Ctrl+Y).",
    ]
    out.append(card(p, ft.Column([ft.Row([bold(f"{i}.", 14, p.accent), txt(s_, 13, p.text, expand=True)],
                                          vertical_alignment=ft.CrossAxisAlignment.START)
                                  for i, s_ in enumerate(steps, 1)], spacing=10)))
    out.append(banner(p, ft.Icons.LOCK_OUTLINE, "Pliki są szyfrowane hasłem synchronizacji (AES). Bez hasła nikt "
                      "nie odczyta Twoich danych z chmury.", p.accent_dim))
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
        files = await app.picker.pick_files(dialog_title="Wybierz MatrixFinance.mfsync (Twój dysk › MatrixFinance)",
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
        """Udostępnij → Twój dysk (Dysk Google / OneDrive / iCloud) → folder MatrixFinance (prosto do chmury)."""
        prepared = prepare_upload()
        if not prepared:
            return
        name, data = prepared
        try:
            result = await app.share.share_files(
                [ft.ShareFile.from_bytes(data, mime_type="application/octet-stream", name=name)],
                title="Zapisz w folderze MatrixFinance (ten sam dysk co komputer)", subject=name)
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
        app.toast("Zapisano plik. Pamiętaj, żeby trafił do folderu MatrixFinance na dysku komputera.")

    if app.files.available and not app.web:  # Android: jeden przycisk, bez ręcznej wysyłki
        return _android(app, password, save_password)
    out.append(password)
    out.append(section(p, "Ręcznie — wybór pliku / Udostępnij"))
    out.append(secondary_button(p, "Pobierz dane z komputera (wybierz plik)", download,
                                ft.Icons.CLOUD_DOWNLOAD_OUTLINED))
    out.append(secondary_button(p, f"Wyślij zmiany na komputer ({len(pending)})", upload,
                                ft.Icons.CLOUD_UPLOAD_OUTLINED))
    out.append(ft.Row([ft.TextButton(content="Zapisz plik zmian w innym miejscu…", on_click=save_elsewhere,
                                     style=ft.ButtonStyle(color=p.muted))], alignment=ft.MainAxisAlignment.END))
    if pending:
        out.append(section(p, "Zmiany czekające na wysłanie"))
        out.append(card(p, ft.Column([txt("• " + sync.describe_op(op), 13, p.text) for op in pending[:30]],
                                     spacing=6)))

    out.append(section(p, "Jak to działa"))
    steps = [
        "Na komputerze (Matrix Finance 2.3.1 lub nowszy): Ustawienia (9) › Synchronizacja z telefonem › dysk "
        "(Dysk Google, OneDrive albo inny folder) i hasło.",
        "Na telefonie zainstaluj aplikację tego samego dysku i zaloguj się na to samo konto (iCloud Drive też "
        "działa, jeśli komputer ma iCloud). Wpisz tu to samo hasło.",
        "iPhone: „Pobierz dane z komputera” (Pliki › Twój dysk › MatrixFinance › MatrixFinance.mfsync) i „Wyślij "
        "zmiany na komputer” (Udostępnij › Zachowaj w Plikach › ten sam dysk › MatrixFinance). Na Androidzie "
        "synchronizacja działa sama (wybór dysku raz).",
        "Komputer dopisze zmiany automatycznie (po zalogowaniu, co 2 minuty, Ctrl+Y). Każda zmiana trafia na "
        "komputer tylko raz — nawet gdy plik zapiszesz kilka razy.",
    ]
    out.append(card(p, ft.Column([ft.Row([bold(f"{i}.", 14, p.accent), txt(s, 13, p.text, expand=True)],
                                          vertical_alignment=ft.CrossAxisAlignment.START)
                                  for i, s in enumerate(steps, 1)], spacing=10)))
    out.append(card(p, ft.Column([
        bold("Nie widzisz swojego dysku przy pobieraniu?", 13, p.warning),
        txt("W aplikacji Pliki › Przeglądaj › „…” › Edytuj włącz swój dysk (aplikacja dysku musi być zainstalowana). "
            "Albo w aplikacji dysku przy pliku MatrixFinance.mfsync wybierz „Pobierz” / „Otwórz w…” i potem wskaż go "
            "tutaj z Pobranych.", 12, p.text),
    ], spacing=4)))
    out.append(banner(p, ft.Icons.LOCK_OUTLINE, "Pliki są szyfrowane hasłem synchronizacji (AES). Bez hasła nikt "
                      "nie odczyta Twoich danych z chmury.", p.accent_dim))
    return out
