"""1.8.2: OneDrive w telefonie — zapis bez obcięcia pliku i stara wersja pliku z komputera.

* dostawca, który przy nadpisaniu nie skraca pliku (krótszy zapis zostawiał końcówkę starej treści → komputer
  nie mógł odszyfrować pliku zmian): odczyt kontrolny i dopełnienie spacjami,
* data zmiany pliku z komputera wg aplikacji dysku (widać, że OneDrive podaje starą wersję),
* „Pobierz świeży plik z komputera” — ponowne wskazanie pliku w oknie „Otwórz” i świeży odczyt."""
from __future__ import annotations

import asyncio

import flet as ft
import pytest

from mf_mobile import connect, diag
from mf_mobile.saved_files import BACKUP, OPS, SNAPSHOT, SavedFiles
from mf_mobile.screens import sync_screen
from mf_mobile.store import PHONE_USER
from src.finance import ledger, storage, sync
from src.utils.crypto_utils import decrypt_bytes
from test_saved_files import _texts
from test_v18 import PASSWORD
from test_v181 import _actions, _make_app, _press, _title

MS_1016 = 1796375818000  # dowolna chwila (ms) — „stara” wersja pliku w aplikacji dysku


@pytest.fixture(autouse=True)
def no_ui_updates(monkeypatch):
    monkeypatch.setattr(ft.BaseControl, "update", lambda self: None)


def _connect(app, saf, folder):
    """Połączenie jak w 1.8.1 (plik zmian już jest w folderze — wskazany w oknie „Otwórz”)."""
    app.store.set_password(PASSWORD)
    files = app.files
    saf.open_uri = saf.put(sync.SNAPSHOT_FILE, (folder / sync.SNAPSHOT_FILE).read_bytes())
    asyncio.run(files.choose(SNAPSHOT))
    asyncio.run(files.pull(force=True))
    saf.open_uri = saf.put(sync.ops_file_name(), b"#" * 2000)  # duży stary plik (jak 668 B w raporcie)
    asyncio.run(files.choose(OPS))
    return files


def _pc_sync(pc, folder):
    storage.set_active_user_db(pc)
    try:
        return sync.sync_folder_now(folder), [dict(t) for t in ledger.fetch_transactions()]
    finally:
        storage.set_active_user_db(PHONE_USER)


def test_provider_without_truncation_gets_padded_file_that_pc_can_read(monkeypatch, pc_folder):
    app, saf = _make_app(monkeypatch, pc_mode=True)
    pc, folder = pc_folder
    files = _connect(app, saf, folder)
    saf.truncate = False  # OneDrive: „wt” nie skraca pliku
    app.store.add_transaction("Wydatek", 9, "Jedzenie", "Karta", "Żabka")
    report = asyncio.run(files.sync(upload_only=True))
    stored = saf.files[files.uri(OPS)]
    assert report.uploaded == 1 and not files.error(OPS)
    assert len(stored) == 2000 and stored.endswith(b" ") and b"####" not in stored  # bez starej końcówki
    assert "Żabka" in decrypt_bytes(stored, PASSWORD).decode("utf-8")  # spacje pomijane przy deszyfrowaniu
    log = "\n".join(diag.entries(app.store))
    assert "nie skrócił pliku" in log and "UWAGA" not in log
    # komputer przyjmuje taki plik
    (folder / sync.ops_file_name()).write_bytes(stored)
    result, transactions = _pc_sync(pc, folder)
    assert len(result.applied) == 1 and not result.rejected
    assert any(t.get("shop") == "Żabka" for t in transactions)


def test_self_test_reports_match_after_padding(monkeypatch, pc_folder):
    app, saf = _make_app(monkeypatch, pc_mode=True)
    _, folder = pc_folder
    files = _connect(app, saf, folder)
    saf.truncate = False
    lines = asyncio.run(files.self_test())
    assert any("zgodne ✓" in line for line in lines), lines


def test_normal_provider_is_not_padded(monkeypatch, pc_folder):
    app, saf = _make_app(monkeypatch, pc_mode=True)
    _, folder = pc_folder
    files = _connect(app, saf, folder)
    asyncio.run(files.sync(force=True))
    stored = saf.files[files.uri(OPS)]
    assert stored == stored.rstrip(b" ") and len(stored) < 2000


def test_backup_padding_still_restores(monkeypatch):
    app, saf = _make_app(monkeypatch, pc_mode=False)
    app.store.set_password(PASSWORD)
    saf.open_uri = saf.put("MatrixFinance-kopia.mfx", b"y" * 400000)
    files: SavedFiles = app.files
    asyncio.run(files.choose(BACKUP))
    saf.truncate = False
    asyncio.run(files.sync(force=True))
    raw = asyncio.run(files.restore_bytes())
    assert len(raw) == 400000 and raw.endswith(b" ")
    assert b"tables" in decrypt_bytes(raw, PASSWORD)


def test_old_cloud_copy_is_visible_and_fresh_pick_reads_again(monkeypatch, pc_folder):
    app, saf = _make_app(monkeypatch, pc_mode=True)
    pc, folder = pc_folder
    files = _connect(app, saf, folder)
    uri = files.uri(SNAPSHOT)
    saf.modified[uri] = MS_1016
    asyncio.run(files.sync())
    stamp = files.cloud_modified(SNAPSHOT)
    assert stamp
    texts = "\n".join(_texts(sync_screen.build(app)))
    assert f"zmieniony {stamp}" in texts and "Pobierz świeży plik z komputera" in texts
    assert "Nie włączaj dla folderu MatrixFinance" in texts  # wskazówka dla OneDrive
    assert stamp in "\n".join(diag.entries(app.store)) and "plik zmieniony (wg dostawcy)" in diag.report(app)
    # komputer zapisał nową wersję; „Pobierz świeży plik” → okno „Otwórz” → ten sam plik → odczyt
    _pc_sync(pc, folder)
    saf.files[uri] = (folder / sync.SNAPSHOT_FILE).read_bytes()
    saf.modified[uri] = MS_1016 + 4 * 60 * 1000
    saf.open_uri = uri
    connect.refresh_start(app)
    assert _title(app) == "Pobierz świeży plik z komputera" and "Otwórz okno" in _actions(app)
    _press(app, "Otwórz okno")
    assert files.cloud_modified(SNAPSHOT) != stamp
    assert files.connected and connect.same_place(app)
    assert "wczytane" in "\n".join(diag.entries(app.store)[-3:])


def test_fresh_pick_cancel_keeps_everything(monkeypatch, pc_folder):
    app, saf = _make_app(monkeypatch, pc_mode=True)
    _, folder = pc_folder
    files = _connect(app, saf, folder)
    before = files.uri(SNAPSHOT)
    saf.cancel = True
    connect.refresh_start(app)
    _press(app, "Otwórz okno")
    assert files.uri(SNAPSHOT) == before and files.connected
