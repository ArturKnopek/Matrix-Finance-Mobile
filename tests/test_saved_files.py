"""Zapamiętane pliki (Android): miejsce wybierane raz, potem zapis/odczyt bez pytania — kopia i synchronizacja."""
from __future__ import annotations

import asyncio
import uuid

import flet as ft
import pytest

from fake_saf import FakeSaf
from mf_mobile.saved_files import BACKUP, OPS, SNAPSHOT, FilesError, SavedFiles
from mf_mobile.screens import backup_screen, sync_screen
from mf_mobile.store import BACKUP_NAME, PHONE_USER, Store
from src.finance import goals, ledger, storage, sync
from test_screens import StubApp

PASSWORD = "haslo-sync"


def run(coro):
    return asyncio.run(coro)


@pytest.fixture()
def solo():
    s = Store()
    s.reset_all()
    s.start_solo(fresh=True)
    s.set_password(PASSWORD)
    return s


def test_backup_chosen_once_then_written_automatically(solo):
    saf = FakeSaf()
    files = SavedFiles(solo, saf)
    assert files.available and not files.configured
    assert run(files.choose(BACKUP))
    assert files.label(BACKUP) == f"OneDrive › {BACKUP_NAME}" and files.configured
    report = run(files.sync())
    assert report.backup == "saved" and saf.files[saf.uri_for(BACKUP_NAME)]
    assert run(files.sync()).backup == "unchanged" and saf.writes == 1  # bez zmian — bez zapisu
    solo.add_transaction("Wydatek", 23.5, "Jedzenie", "Karta", "Piekarnia")
    assert run(files.sync(upload_only=True)).backup == "saved" and saf.writes == 2
    assert files.last_ok(BACKUP) and not files.error(BACKUP)
    # przywrócenie z tego samego pliku (nowy telefon / wyczyszczone dane)
    raw = run(files.restore_bytes())
    solo.reset_all()
    solo.restore_backup(raw, PASSWORD)
    assert any(t["shop"] == "Piekarnia" for t in solo.transactions())


def test_cancel_and_lost_access(solo):
    saf = FakeSaf()
    files = SavedFiles(solo, saf)
    saf.cancel = True
    assert run(files.choose(BACKUP)) is False and not files.remembered(BACKUP)
    saf.cancel = False
    run(files.choose(BACKUP))
    solo.add_transaction("Wydatek", 5, "Jedzenie", "Karta", "Żabka")
    saf.fail = "SecurityException: Permission Denial"
    with pytest.raises(FilesError) as err:
        run(files.sync())
    assert "wybierz go ponownie" in str(err.value) and files.error(BACKUP)
    assert solo.backup_needed  # kopia nie oznaczona jako zrobiona
    saf.fail = ""
    run(files.choose(BACKUP))  # ponowny wybór czyści błąd
    assert not files.error(BACKUP) and run(files.sync()).backup == "saved"
    files.forget(BACKUP)
    assert not files.configured


def test_not_persisted_provider_is_reported(solo):
    saf = FakeSaf()
    saf.persist = False
    files = SavedFiles(solo, saf)
    run(files.choose(BACKUP))
    assert not files.persisted(BACKUP)


def test_unavailable_on_iphone(solo):
    files = SavedFiles(solo, None)
    assert not files.available and not files.configured
    assert run(files.sync()).backup == ""
    with pytest.raises(FilesError):
        run(files.choose(BACKUP))


def test_pc_mode_round_trip_with_remembered_files(tmp_path):
    phone = Store()
    phone.reset_all()
    phone.set_password(PASSWORD)
    # „komputer”: własna baza, migawka w folderze OneDrive
    pc = uuid.uuid4().hex
    storage.init_user_db(storage.set_active_user_db(pc), 2000, 100)
    goals.add_piggy_bank("Rower", 2500, "Karta")
    sync.set_sync_setting(sync.SET_PASSWORD, PASSWORD)
    folder = tmp_path / "OneDrive" / "MatrixFinance"
    sync.sync_folder_now(folder)
    storage.set_active_user_db(PHONE_USER)

    saf = FakeSaf()
    saf.open_uri = saf.put(sync.SNAPSHOT_FILE, (folder / sync.SNAPSHOT_FILE).read_bytes())
    files = SavedFiles(phone, saf)
    assert run(files.choose(SNAPSHOT)) and run(files.choose(OPS))
    assert files.label(SNAPSHOT) == "OneDrive › MatrixFinance.mfsync"
    report = run(files.sync())
    assert report.downloaded and phone.has_data and phone.goals()[0]["name"] == "Rower"
    assert not run(files.sync()).downloaded  # ten sam plik — bez ponownego wczytywania

    phone.add_transaction("Wydatek", 40, "Jedzenie", "Karta", "Lidl")
    report = run(files.sync(upload_only=True))
    assert report.uploaded == 1
    ops_bytes = saf.files[saf.uri_for(sync.ops_file_name())]
    assert ops_bytes

    # komputer czyta plik zmian z folderu (OneDrive go zsynchronizował) i zapisuje nową migawkę
    storage.set_active_user_db(pc)
    (folder / sync.ops_file_name()).write_bytes(ops_bytes)
    result = sync.sync_folder_now(folder)
    assert len(result.applied) == 1
    assert any(t["shop"] == "Lidl" for t in ledger.fetch_transactions())
    storage.set_active_user_db(PHONE_USER)
    saf.files[saf.open_uri] = (folder / sync.SNAPSHOT_FILE).read_bytes()
    report = run(files.sync())
    assert report.downloaded and report.confirmed == 1 and phone.pending() == []


class FilesApp(StubApp):
    def __init__(self, store, saf):
        super().__init__(store)
        self.files = SavedFiles(store, saf)
        self.subpage, self.tab = None, 0


@pytest.fixture(autouse=True)
def no_ui_updates(monkeypatch):
    monkeypatch.setattr(ft.BaseControl, "update", lambda self: None)


def _texts(controls):
    """Teksty na ekranie, łącznie z napisami na przyciskach."""
    from test_v14 import _all

    out = []
    for ctl in controls:
        for c in _all(ctl):
            if isinstance(c, ft.Text) and c.value:
                out.append(str(c.value))
            elif isinstance(c, (ft.FilledButton, ft.OutlinedButton, ft.TextButton)) and isinstance(c.content, str):
                out.append(c.content)
    return out


def test_screens_show_location_and_no_azure(solo):
    saf = FakeSaf()
    app = FilesApp(solo, saf)
    texts = _texts(backup_screen.build(app))
    assert "Wybierz miejsce kopii (raz)" in texts and not any("Azure" in t or "Client ID" in t for t in texts)
    run(app.files.choose(BACKUP))
    texts = _texts(backup_screen.build(app))
    assert f"OneDrive › {BACKUP_NAME}" in texts and "Zapisz kopię teraz" in texts
    assert "Przywróć dane z tej kopii" in texts
    # tryb z komputerem
    solo.use_pc_mode()
    texts = _texts(sync_screen.build(app))
    assert "Wybierz plik z komputera (raz)" in texts and "Wybierz miejsce pliku zmian (raz)" in texts
    assert not any("Azure" in t or "Client ID" in t or "portal.azure" in t for t in texts)
    # iPhone: tylko ręcznie
    app.web = True
    app.files = SavedFiles(solo, None)
    assert any("Na iPhonie" in t for t in _texts(sync_screen.build(app)))
