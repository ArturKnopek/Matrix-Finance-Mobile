"""
Wskazanie plików w chmurze (Android) — dla każdego dysku tak samo: Dysk Google, OneDrive albo inne miejsce.

Synchronizacja z komputerem: przycisk dysku → dwa systemowe okna (Android pozwala aplikacjom wskazywać pliki):
  1. „Otwórz” — plik MatrixFinance.mfsync, który zapisuje program na komputerze (wyznacza folder synchronizacji);
     od razu jest wczytywany, co sprawdza też hasło,
  2. plik zmian telefonu (telefon-XXXXXX.mfops) w TYM SAMYM folderze — sposób zależy od dysku, na którym naprawdę
     leży plik z kroku 1: zwykle okno „Zapisz” (startuje w folderze pliku z kroku 1); OneDrive nie ma okna „Zapisz”,
     więc „Udostępnij › OneDrive” tworzy plik, a potem wskazuje się go raz w oknie „Otwórz”.
Kopia zapasowa (bez komputera): przycisk dysku → ten sam krok 2 dla pliku kopii.
Potem wszystko dzieje się samo. Każdy krok trafia do dziennika diagnostyki (Ustawienia › Diagnostyka).
"""

from __future__ import annotations

from typing import Any, Awaitable, Callable, List, Optional, Tuple

import flet as ft

from mf_mobile import clouds, diag
from mf_mobile.saved_files import BACKUP, OPS, SNAPSHOT, FilesError, read_only_provider, send_file_name
from mf_mobile.ui import bold, txt
from src.finance import sync

Done = Callable[[Any], Awaitable[bool]]


def _authority(app: Any, role: str) -> str:
    return app.store.setting(f"local_files_{role}_authority")


def same_place(app: Any) -> bool:
    """Czy dane z komputera i plik zmian telefonu są u tego samego dostawcy (np. oba w OneDrive)."""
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
        content=ft.Column([txt(x, 13, p.text) for x in lines if x], tight=True, spacing=8,
                          scroll=ft.ScrollMode.AUTO),
        actions=actions, actions_alignment=ft.MainAxisAlignment.END))


# ---------------------------------------------------------------------------- plik do zapisu (zmiany / kopia)

def _file_word(role: str) -> str:
    return "zmian" if role == OPS else "kopii"


async def _choose_writable(app: Any, role: str, existing: bool, initial_uri: Optional[str], done: Done) -> bool:
    files = app.files
    try:
        ok = await files.choose(role, existing=existing, initial_uri=initial_uri)
    except FilesError as e:
        app.render()
        app.toast(str(e), error=True)
        return False
    except Exception as e:
        diag.log(app.store, f"{role}: okno wyboru — błąd {e}")
        app.toast(f"Nie udało się otworzyć okna: {e}", error=True)
        return False
    if not ok:
        app.render()
        app.toast("Anulowano — bez pliku zmian telefon tylko wczytuje dane z komputera." if role == OPS
                  else "Anulowano — nic nie zapamiętano.", error=role == OPS)
        return False
    return await done(app)


def writable_step(app: Any, role: str, kind: str, done: Done, title: str,
                  initial_uri: Optional[str] = None) -> None:
    """Okno kroku „plik do zapisu” dopasowane do dysku: „Zapisz” albo (OneDrive) „Udostępnij” + wskazanie."""
    files, store = app.files, app.store
    c = clouds.CLOUDS[kind]
    name = files.expected_name(role)
    if role == OPS:
        where = (f"w TYM SAMYM folderze co {sync.SNAPSHOT_FILE} ({c.name} › MatrixFinance) — tam program na "
                 "komputerze odbiera zmiany z telefonu")
    else:
        where = f"w folderze na dysku {c.name} (np. MatrixFinance)"

    async def pick_existing(a: Any) -> bool:
        return await _choose_writable(a, role, True, initial_uri, done)

    async def create(a: Any) -> bool:
        return await _choose_writable(a, role, False, initial_uri, done)

    async def share_create(a: Any) -> bool:
        from mf_mobile import files as files_mod

        try:
            data = store.backup_bytes() if role == BACKUP else store.ops_file()[1]
        except ValueError as e:
            a.toast(str(e), error=True)
            return False
        diag.log(store, f"{role}: tworzenie pliku {name} przez Udostępnij ({c.name})")
        if not await files_mod.deliver(a, name, data, title=f"Zapisz w {c.name} › MatrixFinance"):
            diag.log(store, f"{role}: Udostępnij — anulowano")
            return False
        diag.log(store, f"{role}: plik przekazany do Udostępnij — teraz wskazanie")
        _dialog(a, "Teraz wskaż utworzony plik", [
            f"Wskaż {name} w oknie „Otwórz”: {c.where}.",
            f"Jeśli pliku jeszcze nie widać, odczekaj chwilę ({c.name} go wysyła) i odśwież okno.",
        ], ("Wskaż plik", pick_existing))
        return True

    existing = ("Plik już tam jest — wskaż go", pick_existing)
    if c.can_create:
        _dialog(app, title, [
            f"Zapisz plik {name} {where}.",
            f"Okno otworzy się w tym folderze (jeśli nie — przejdź: {c.where}) — dotknij „Zapisz”."
            if initial_uri else f"W oknie: {c.where} — dotknij „Zapisz”.",
        ], (f"Zapisz plik {_file_word(role)}", create), existing)
    else:
        _dialog(app, title, [
            f"{c.name} nie pozwala innym aplikacjom tworzyć nowych plików, dlatego raz, w dwóch krokach:",
            f"1. „Utwórz plik” — otworzy się Udostępnij: wybierz {c.name} › folder MatrixFinance › Prześlij "
            f"(plik {name} {where}).",
            "2. Wskaż ten plik w oknie „Otwórz” — od tej chwili telefon sam go nadpisuje.",
            c.tip,
        ], ("Utwórz plik", share_create), existing)


# ---------------------------------------------------------------------------- synchronizacja z komputerem

def start(app: Any, cloud: Optional[str] = None, change: bool = False) -> None:
    """Przycisk dysku (Dysk Google / OneDrive / Inne miejsce) albo „Zmień dysk / folder”."""
    store = app.store
    if len(store.password or "") < 6:
        app.toast("Najpierw wpisz hasło synchronizacji (to samo co na komputerze, min. 6 znaków).", error=True)
        return
    key = cloud if cloud in clouds.CLOUDS else clouds.chosen(store)
    clouds.set_chosen(store, key)
    c = clouds.CLOUDS[key]
    app.view_state["connect_change"] = change
    diag.log(store, f"łączenie: start — {c.name}" + (" (zmiana folderu)" if change else ""))
    _dialog(app, f"Krok 1 z 2 — {c.name}: plik z komputera", [
        f"Wskaż plik {sync.SNAPSHOT_FILE} w folderze synchronizacji ({c.name}) — tym samym, który program na "
        "komputerze ma w Ustawieniach › Synchronizacja z telefonem.",
        f"W oknie: {c.where} › dotknij plik.",
        c.tip,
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
    kind = clouds.kind_of(_authority(app, SNAPSHOT))
    if kind != clouds.chosen(store):
        diag.log(store, f"łączenie: plik leży na „{clouds.CLOUDS[kind].name}” (wybrano "
                        f"„{clouds.CLOUDS[clouds.chosen(store)].name}”) — dalej według miejsca pliku")
        clouds.set_chosen(store, kind)
    change = bool(app.view_state.pop("connect_change", False))
    if read_only_provider(_authority(app, SNAPSHOT)):
        # nowa aplikacja OneDrive: każdy plik tylko do odczytu — pliku zmian nie da się nadpisywać, więc bez kroku 2;
        # dane z komputera wczytują się same, zmiany z telefonu idą przyciskiem „Wyślij zmiany” (Udostępnij)
        diag.log(store, "łączenie: dysk daje innym aplikacjom pliki tylko do odczytu — bez pliku zmian; zmiany "
                        "z telefonu przez „Wyślij zmiany” (Udostępnij)")
        if files.remembered(OPS):
            files.forget(OPS)
        files.set_share_mode(True)
        return await finish(app)
    files.set_share_mode(False)
    if not change and _authority(app, OPS) == _authority(app, SNAPSHOT) and await files.usable(OPS):
        diag.log(store, "łączenie: plik zmian z poprzedniego połączenia nadal działa — bez kroku 2")
        return await finish(app)
    app.render()
    writable_step(app, OPS, kind, finish, "Krok 2 z 2 — plik zmian telefonu", initial_uri=files.uri(SNAPSHOT) or None)
    return True


async def step2(app: Any, existing: bool = False) -> bool:
    """Krok 2 bez okna z instrukcją: nowy plik w oknie „Zapisz” albo (existing) istniejący w oknie „Otwórz”."""
    return await _choose_writable(app, OPS, existing, app.files.uri(SNAPSHOT) or None, finish)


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
    place = files.place() or clouds.CLOUDS[clouds.chosen(store)].name
    diag.log(store, f"łączenie: gotowe ({place}); {report.text()}")
    app.render()
    if files.share_mode:
        p = app.p
        app.show(ft.AlertDialog(
            bgcolor=p.panel, title=bold(f"Połączono ({place})", 17),
            content=ft.Column([txt(x, 13, p.text) for x in share_help(place)], tight=True, spacing=8,
                              scroll=ft.ScrollMode.AUTO),
            actions=[ft.FilledButton(content="Rozumiem", on_click=lambda e: app.close(), bgcolor=p.accent,
                                     color=p.on_accent)]))
        return True
    if not same_place(app):
        app.toast("Uwaga: plik zmian jest w innym miejscu niż dane z komputera — komputer go nie zobaczy. "
                  "Użyj „Zmień dysk / folder”.", error=True)
    else:
        app.toast(f"Połączono ({place}). Synchronizacja działa sama: po każdej zmianie, przy otwarciu aplikacji "
                  "i co 2 minuty.")
    return True


def share_help(place: str) -> List[str]:
    return [
        "Dane z komputera wczytują się same: przy otwarciu aplikacji, po powrocie do niej i co 2 minuty.",
        f"Aplikacja {place} w telefonie daje innym aplikacjom pliki tylko do odczytu, więc zmian z telefonu nie da "
        "się zapisywać w chmurze automatycznie.",
        f"Zmiany z telefonu wysyłasz przyciskiem „Wyślij zmiany” (Pulpit albo Synchronizacja): Udostępnij › "
        f"{place} › folder MatrixFinance › Prześlij. Komputer dopisze je sam (co 2 minuty) i potwierdzi.",
    ]


async def send_by_share(app: Any) -> bool:
    """„Wyślij zmiany”: plik zmian przez Udostępnij do folderu synchronizacji (dysk tylko do odczytu)."""
    from mf_mobile import files as files_mod

    store, files = app.store, app.files
    pending = store.pending()
    if not pending:
        app.toast("Brak zmian do wysłania.")
        return False
    if len(store.password or "") < 6:
        app.toast("Najpierw wpisz hasło synchronizacji (Synchronizacja).", error=True)
        return False
    place = files.place() or clouds.CLOUDS[clouds.chosen(store)].name
    name = send_file_name()
    try:
        data = store.ops_file()[1]
    except (ValueError, sync.SyncError) as e:
        app.toast(str(e), error=True)
        return False
    diag.log(store, f"wysyłka zmian przez Udostępnij: {name} ({len(pending)} zm., {len(data)} B)")
    if not await files_mod.deliver(app, name, data, title=f"Wyślij do {place} › MatrixFinance"):
        diag.log(store, "wysyłka zmian: anulowano")
        return False
    store.mark_sent()
    diag.log(store, "wysyłka zmian: przekazano do Udostępnij")
    app.render()
    app.toast(f"Wysłano ({len(pending)}). Komputer dopisze zmiany, gdy {place} pobierze plik — potem znikną z listy.")
    return True


def recreate_ops(app: Any) -> None:
    """„Utwórz plik zmian ponownie” — gdy dostawca przestał pozwalać na zapis do zapamiętanego pliku zmian."""
    kind = clouds.kind_of(_authority(app, SNAPSHOT))
    diag.log(app.store, f"plik zmian: tworzenie od nowa ({clouds.CLOUDS[kind].name})")
    writable_step(app, OPS, kind, finish, "Plik zmian telefonu — od nowa",
                  initial_uri=app.files.uri(SNAPSHOT) or None)


def refresh_start(app: Any) -> None:
    """„Pobierz świeży plik z komputera”: aplikacja dysku w telefonie (zwłaszcza OneDrive) potrafi długo podawać
    starą wersję pliku. Okno „Otwórz” odświeża folder u dostawcy — po wskazaniu pliku odczyt jest świeży."""
    place = app.files.place() or clouds.CLOUDS[clouds.chosen(app.store)].name
    _dialog(app, "Pobierz świeży plik z komputera", [
        f"Otworzy się okno plików w folderze synchronizacji ({place}).",
        "Pociągnij listę w dół (odświeża folder), sprawdź godzinę przy "
        f"{sync.SNAPSHOT_FILE} — powinna być taka jak ostatni zapis na komputerze — i dotknij ten plik.",
        "Jeśli godzina jest starsza, aplikacja dysku w telefonie jeszcze nie pobrała nowej wersji: otwórz ją "
        "(np. OneDrive › folder MatrixFinance), odśwież i spróbuj ponownie.",
    ], ("Otwórz okno", refresh_snapshot))


async def refresh_snapshot(app: Any) -> bool:
    files, store = app.files, app.store
    diag.log(store, "pobranie świeżego pliku z komputera — okno „Otwórz”")
    try:
        if not await files.choose(SNAPSHOT, initial_uri=files.uri(SNAPSHOT) or None):
            app.toast("Anulowano — nic nie zmieniono.")
            return False
        report = await files.pull(force=True)
    except (FilesError, sync.SyncError) as e:
        app.render()
        app.toast(str(e), error=True)
        return False
    except Exception as e:
        diag.log(store, f"pobranie świeżego pliku — błąd {e}")
        app.toast(f"Nie udało się: {e}", error=True)
        return False
    app.sync_status = report.text().capitalize()
    app.render()
    if not same_place(app):
        app.toast("Uwaga: wskazany plik jest u innego dostawcy niż plik zmian telefonu — komputer nie zobaczy "
                  "zmian z telefonu. Użyj „Zmień dysk / folder”.", error=True)
    else:
        app.toast(f"Wczytano dane z komputera z {sync.format_stamp(report.snapshot_at)}"
                  + (f" (plik zmieniony {files.cloud_modified(SNAPSHOT)})." if files.cloud_modified(SNAPSHOT) else "."))
    return True


# ---------------------------------------------------------------------------- kopia zapasowa (bez komputera)

def backup_start(app: Any, cloud: str) -> None:
    """Przycisk dysku w Kopii zapasowej: miejsce pliku kopii (raz), potem kopia zapisuje się sama."""
    key = cloud if cloud in clouds.CLOUDS else clouds.GDRIVE
    clouds.set_chosen(app.store, key)
    diag.log(app.store, f"kopia: wybór miejsca — {clouds.CLOUDS[key].name}")
    writable_step(app, BACKUP, key, backup_done, f"Kopia zapasowa — {clouds.CLOUDS[key].name}")


async def backup_done(app: Any) -> bool:
    files = app.files
    app.render()
    note = "" if files.persisted(BACKUP) else " Uwaga: ten dostawca nie pozwala zapamiętać pliku na stałe."
    app.toast(f"Zapamiętano: {files.label(BACKUP)}.{note} Sprawdzam zapis…")
    app.background_sync(upload_only=True, quiet=False, force=True)
    return True
