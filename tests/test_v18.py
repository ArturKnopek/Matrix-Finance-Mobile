"""1.8: synchronizacja jednym przyciskiem (Dysk Google), automatycznie przy powrocie i co 2 minuty, diagnostyka,
pełna wersja także na Androidzie."""
from __future__ import annotations

import asyncio
import time
import uuid

import flet as ft
import pytest

from fake_saf import GDRIVE, FakeSaf
from mf_mobile import connect, diag
from mf_mobile.app import MobileApp
from mf_mobile.saved_files import SavedFiles
from mf_mobile.screens import diag_screen, settings, sync_screen
from mf_mobile.store import PHONE_USER, Store
from src.finance import goals, ledger, storage, sync
from test_saved_files import _texts
from test_v17 import FakePage

PASSWORD = "haslo-sync"


@pytest.fixture(autouse=True)
def no_ui_updates(monkeypatch):
    monkeypatch.setattr(ft.BaseControl, "update", lambda self: None)


def run(coro):
    return asyncio.run(coro)


@pytest.fixture()
def pc_folder(tmp_path):
    """„Komputer”: własna baza i folder synchronizacji (Dysk Google na komputerze) z plikiem MatrixFinance.mfsync."""
    pc = uuid.uuid4().hex
    storage.init_user_db(storage.set_active_user_db(pc), 3000, 100)
    goals.add_piggy_bank("Wakacje", 4000, "Karta")
    sync.set_sync_setting(sync.SET_PASSWORD, PASSWORD)
    folder = tmp_path / "Mój dysk" / "MatrixFinance"
    sync.sync_folder_now(folder)
    storage.set_active_user_db(PHONE_USER)
    return pc, folder


@pytest.fixture()
def phone(monkeypatch):
    monkeypatch.delenv("MF_FULL", raising=False)
    store = Store()
    store.reset_all()
    store.use_pc_mode()
    a = MobileApp(FakePage())
    saf = FakeSaf()
    saf.authority = GDRIVE
    a.files = SavedFiles(a.store, saf)
    a.start()
    return a, saf


def _alerts(app) -> list:
    return [d for d in app.page.dialogs if isinstance(d, ft.AlertDialog)]


def _dialog_title(app) -> str:
    d = _alerts(app)[-1]
    return d.title.value if isinstance(d.title, ft.Text) else str(d.title)


def test_one_button_connect_and_full_round_trip(phone, pc_folder):
    app, saf = phone
    pc, folder = pc_folder
    store = app.store
    texts = _texts(sync_screen.build(app))
    assert "Wskaż folder na Dysku Google" in texts and "Synchronizuj teraz" not in texts
    assert not any("Wyślij zmiany" in t or "Pobierz dane" in t for t in texts)  # bez ręcznej synchronizacji

    connect.start(app)  # bez hasła — najpierw hasło
    assert not _alerts(app)
    store.set_password(PASSWORD)
    connect.start(app)
    assert "Krok 1 z 2" in _dialog_title(app)

    saf.open_uri = saf.put(sync.SNAPSHOT_FILE, (folder / sync.SNAPSHOT_FILE).read_bytes())
    assert run(connect.step1(app))
    assert store.has_data and store.goals()[0]["name"] == "Wakacje"  # wczytane od razu (hasło pasuje)
    assert "Krok 2 z 2" in _dialog_title(app)

    assert run(connect.step2(app))
    assert saf.initial_uri == saf.open_uri  # okno „Zapisz” startuje w folderze pliku z komputera
    assert saf.created == [sync.ops_file_name()]
    ops_uri = saf.uri_for(sync.ops_file_name())
    assert len(saf.files[ops_uri]) > 50  # zapis próbny od razu
    assert app.files.connected and app.files.auto and app.can_auto_sync()
    texts = _texts(sync_screen.build(app))
    assert "Synchronizuj teraz" in texts and "Folder: Dysk Google" in texts
    assert "Wskaż folder na Dysku Google" not in texts

    # zmiana na telefonie -> plik zmian -> „komputer” ją przyjmuje -> nowe dane -> telefon dostaje potwierdzenie
    store.add_transaction("Wydatek", 37.5, "Jedzenie", "Karta", "Biedronka")
    report = run(app.files.sync(upload_only=True))
    assert report.uploaded == 1 and store.pending()
    storage.set_active_user_db(pc)
    (folder / sync.ops_file_name()).write_bytes(saf.files[ops_uri])
    result = sync.sync_folder_now(folder)
    assert len(result.applied) == 1 and any(t["shop"] == "Biedronka" for t in ledger.fetch_transactions())
    storage.set_active_user_db(PHONE_USER)
    saf.files[saf.open_uri] = (folder / sync.SNAPSHOT_FILE).read_bytes()
    report = run(app.files.sync())
    assert report.downloaded and report.confirmed == 1 and store.pending() == []

    log = "\n".join(diag.entries(store))
    for needle in ("okno „Otwórz”", "okno „Zapisz jako”", "zapisano", "odczytano", "dane z komputera wczytane",
                   "łączenie: gotowe"):
        assert needle in log, needle
    rep = diag.report(app)
    assert "Dysk Google › MatrixFinance.mfsync" in rep and PASSWORD not in rep


def test_wrong_password_stops_at_step_one(phone, pc_folder):
    app, saf = phone
    _, folder = pc_folder
    app.store.set_password("inne-haslo")
    saf.open_uri = saf.put(sync.SNAPSHOT_FILE, (folder / sync.SNAPSHOT_FILE).read_bytes())
    assert run(connect.step1(app)) is False
    assert not _alerts(app) and not app.store.has_data
    assert "nie wczytano" in "\n".join(diag.entries(app.store))


def test_reconnect_reuses_ops_file_and_change_asks_again(phone, pc_folder):
    app, saf = phone
    _, folder = pc_folder
    app.store.set_password(PASSWORD)
    saf.open_uri = saf.put(sync.SNAPSHOT_FILE, (folder / sync.SNAPSHOT_FILE).read_bytes())
    run(connect.step1(app))
    run(connect.step2(app))
    dialogs = len(_alerts(app))
    # ponowne „Wskaż folder” (np. po wyczyszczeniu błędu): działający plik zmian u tego samego dostawcy — bez kroku 2
    run(connect.step1(app))
    assert len(_alerts(app)) == dialogs and saf.created == [sync.ops_file_name()]
    # „Zmień folder” — krok 2 zawsze
    connect.start(app, change=True)
    run(connect.step1(app))
    assert "Krok 2 z 2" in _dialog_title(app)
    # plik zmian u innego dostawcy niż dane z komputera — ostrzeżenie na ekranie
    app.store.set_setting("local_files_ops_authority", "com.microsoft.skydrive.content.StorageAccessProvider")
    assert not connect.same_place(app)
    assert any("innym miejscu" in t for t in _texts(sync_screen.build(app)))


def test_self_test_writes_and_reads_back(phone, pc_folder):
    app, saf = phone
    _, folder = pc_folder
    app.store.set_password(PASSWORD)
    saf.open_uri = saf.put(sync.SNAPSHOT_FILE, (folder / sync.SNAPSHOT_FILE).read_bytes())
    run(connect.step1(app))
    run(connect.step2(app))
    lines = run(app.files.self_test())
    assert any("hasło pasuje ✓" in x for x in lines) and any("zgodne ✓" in x for x in lines)
    texts = _texts(diag_screen.build(app))
    assert "Test plików teraz" in texts and "Kopiuj raport" in texts and "Udostępnij raport" in texts
    assert any("Dziennik — ostatnie" in t for t in texts)


def test_auto_sync_on_resume_periodic_and_leave(phone, pc_folder, monkeypatch):
    app, saf = phone
    _, folder = pc_folder
    app.store.set_password(PASSWORD)
    saf.open_uri = saf.put(sync.SNAPSHOT_FILE, (folder / sync.SNAPSHOT_FILE).read_bytes())
    run(connect.step1(app))
    run(connect.step2(app))
    calls = []
    monkeypatch.setattr(app, "background_sync", lambda **kw: calls.append(kw))
    tasks = []
    monkeypatch.setattr(app.page, "run_task", lambda fn, *a: tasks.append((fn.__name__, a)), raising=False)
    app.store.add_transaction("Wydatek", 10, "Jedzenie", "Karta", "Żabka")
    app._on_lifecycle(type("E", (), {"state": ft.AppLifecycleState.PAUSE})())
    assert ("_sync_task", (True, True, False, False)) in tasks  # wyjście z aplikacji — zapis od razu
    app._hidden_at = time.monotonic() - 30
    app._on_lifecycle(type("E", (), {"state": ft.AppLifecycleState.RESUME})())
    assert calls and calls[-1].get("upload_only") is False  # powrót — odczyt danych z komputera
    calls.clear()
    app._on_lifecycle(type("E", (), {"state": ft.AppLifecycleState.SHOW})())
    assert not calls  # SHOW zaraz po RESUME — bez drugiej synchronizacji
    assert "powrót do aplikacji" in "\n".join(diag.entries(app.store))


def test_settings_have_diagnostics(phone):
    app, _ = phone
    texts = _texts(settings.build(app))
    assert any(t.startswith("Diagnostyka (") for t in texts)
    app.open_subpage("diag")
    assert app.subpage == "diag"
