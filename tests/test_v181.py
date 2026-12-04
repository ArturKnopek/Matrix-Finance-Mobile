"""1.8.1: uniwersalny wybór dysku (Dysk Google / OneDrive / inne miejsce) — synchronizacja i kopia zapasowa.
Krok z plikiem do zapisu dopasowuje się do dysku, na którym naprawdę leży plik."""
from __future__ import annotations

import asyncio

import flet as ft
import pytest

from fake_saf import GDRIVE, ONEDRIVE, FakeSaf
from mf_mobile import clouds, connect, diag
from mf_mobile import files as files_mod
from mf_mobile.app import MobileApp
from mf_mobile.saved_files import BACKUP, OPS, SavedFiles
from mf_mobile.screens import backup_screen
from mf_mobile.store import BACKUP_NAME, Store
from src.finance import sync
from test_saved_files import _texts
from test_v17 import FakePage
from test_v18 import PASSWORD

DROPBOX = "com.dropbox.android.document"


@pytest.fixture(autouse=True)
def no_ui_updates(monkeypatch):
    monkeypatch.setattr(ft.BaseControl, "update", lambda self: None)


def _make_app(monkeypatch, pc_mode: bool):
    monkeypatch.delenv("MF_FULL", raising=False)
    store = Store()
    store.reset_all()
    if pc_mode:
        store.use_pc_mode()
    else:
        store.start_solo(fresh=True)
    a = MobileApp(FakePage())
    saf = FakeSaf()
    a.files = SavedFiles(a.store, saf)
    a.start()
    a.page.run_task = lambda fn, *args: asyncio.run(fn(*args))  # przyciski w oknach uruchamiają kroki naprawdę
    a.background_sync = lambda **kw: None
    return a, saf


@pytest.fixture()
def phone(monkeypatch):
    return _make_app(monkeypatch, pc_mode=True)


@pytest.fixture()
def solo_phone(monkeypatch):
    return _make_app(monkeypatch, pc_mode=False)


def _last_dialog(app) -> ft.AlertDialog:
    return [d for d in app.page.dialogs if isinstance(d, ft.AlertDialog)][-1]


def _title(app) -> str:
    t = _last_dialog(app).title
    return t.value if isinstance(t, ft.Text) else str(t)


def _actions(app) -> dict:
    return {a.content: a for a in _last_dialog(app).actions if isinstance(a.content, str)}


def _press(app, label: str) -> None:
    _actions(app)[label].on_click(None)


@pytest.fixture()
def shared(monkeypatch):
    """„Udostępnij › OneDrive › MatrixFinance › Prześlij” — plik trafia do OneDrive."""
    sent = []

    def install(saf):
        async def deliver(app, name, data, mime="application/octet-stream", title=""):
            sent.append((name, title))
            saf.open_uri = saf.put(name, data)  # teraz można go wskazać w oknie „Otwórz”
            return True

        monkeypatch.setattr(files_mod, "deliver", deliver)
        return sent
    return install


def test_onedrive_creates_phone_file_via_share_then_points_to_it(phone, pc_folder, shared):
    app, saf = phone
    _, folder = pc_folder
    sent = shared(saf)
    app.store.set_password(PASSWORD)
    connect.start(app, clouds.ONEDRIVE)
    assert _title(app) == "Krok 1 z 2 — OneDrive: plik z komputera"
    saf.open_uri = saf.put(sync.SNAPSHOT_FILE, (folder / sync.SNAPSHOT_FILE).read_bytes())
    _press(app, "Wskaż plik")
    assert app.store.has_data and "Krok 2 z 2" in _title(app)
    acts = _actions(app)
    assert "Utwórz plik" in acts and "Plik już tam jest — wskaż go" in acts and "Zapisz plik zmian" not in acts
    _press(app, "Utwórz plik")
    assert sent == [(sync.ops_file_name(), "Zapisz w OneDrive › MatrixFinance")]
    assert _title(app) == "Teraz wskaż utworzony plik"
    _press(app, "Wskaż plik")
    files = app.files
    assert files.connected and saf.created == []  # bez okna „Zapisz” (OneDrive go nie ma)
    assert files.label(OPS) == f"OneDrive › {sync.ops_file_name()}" and connect.same_place(app)
    assert len(saf.files[saf.uri_for(sync.ops_file_name())]) > 50  # zapis próbny do pliku w OneDrive
    assert "Zmień dysk / folder" in _texts(__import__("mf_mobile.screens.sync_screen", fromlist=["x"]).build(app))


def test_steps_follow_the_drive_where_the_file_really_is(phone, pc_folder):
    app, saf = phone
    _, folder = pc_folder
    app.store.set_password(PASSWORD)
    connect.start(app, clouds.GDRIVE)  # wybrano Dysk Google, ale plik z komputera jest w OneDrive
    saf.open_uri = saf.put(sync.SNAPSHOT_FILE, (folder / sync.SNAPSHOT_FILE).read_bytes())
    _press(app, "Wskaż plik")
    assert "Utwórz plik" in _actions(app)  # krok 2 jak dla OneDrive
    assert clouds.chosen(app.store) == clouds.ONEDRIVE
    assert "dalej według miejsca pliku" in "\n".join(diag.entries(app.store))


@pytest.mark.parametrize("authority,cloud", [(GDRIVE, clouds.GDRIVE), (DROPBOX, clouds.OTHER)])
def test_other_drives_use_the_save_window(phone, pc_folder, authority, cloud):
    app, saf = phone
    _, folder = pc_folder
    saf.authority = authority
    app.store.set_password(PASSWORD)
    connect.start(app, cloud)
    saf.open_uri = saf.put(sync.SNAPSHOT_FILE, (folder / sync.SNAPSHOT_FILE).read_bytes())
    _press(app, "Wskaż plik")
    assert "Zapisz plik zmian" in _actions(app) and "Utwórz plik" not in _actions(app)
    _press(app, "Zapisz plik zmian")
    assert saf.created == [sync.ops_file_name()] and saf.initial_uri == saf.open_uri
    assert app.files.connected and clouds.kind_of(authority) == cloud


def test_password_required_before_choosing_drive(phone):
    app, _ = phone
    connect.start(app, clouds.ONEDRIVE)
    assert not [d for d in app.page.dialogs if isinstance(d, ft.AlertDialog)]


def test_backup_drive_choice(solo_phone, shared):
    app, saf = solo_phone
    app.store.set_password(PASSWORD)
    texts = _texts(backup_screen.build(app))
    assert "Dysk Google" in texts and "OneDrive" in texts and any(t.startswith("Inne miejsce") for t in texts)
    # OneDrive: Udostępnij + wskazanie
    sent = shared(saf)
    connect.backup_start(app, clouds.ONEDRIVE)
    assert _title(app) == "Kopia zapasowa — OneDrive" and "Utwórz plik" in _actions(app)
    _press(app, "Utwórz plik")
    assert sent[0][0] == BACKUP_NAME
    _press(app, "Wskaż plik")
    assert app.files.label(BACKUP) == f"OneDrive › {BACKUP_NAME}"
    texts = _texts(backup_screen.build(app))
    assert "Zmień miejsce" in texts and "Zapisz kopię teraz" in texts
    # zmiana na Dysk Google: okno „Zapisz”
    saf.authority = GDRIVE
    connect.backup_start(app, clouds.GDRIVE)
    assert "Zapisz plik kopii" in _actions(app)
    _press(app, "Zapisz plik kopii")
    assert saf.created == [BACKUP_NAME] and app.files.label(BACKUP) == f"Dysk Google › {BACKUP_NAME}"


def test_kind_of_providers():
    assert clouds.kind_of(ONEDRIVE) == clouds.ONEDRIVE
    assert clouds.kind_of(GDRIVE) == clouds.GDRIVE
    assert clouds.kind_of("com.android.providers.downloads.documents") == clouds.OTHER
    assert clouds.kind_of("") == clouds.OTHER
