"""1.8.5: nowa aplikacja OneDrive daje innym aplikacjom pliki tylko do odczytu (dostawca
com.microsoft.skydrive.documents, pliki ze „streamcache”) — dane z komputera wczytują się same, a zmiany z telefonu
idą przyciskiem „Wyślij zmiany” (Udostępnij) jako jednorazowy plik, który komputer dopisuje i przenosi do
„przetworzone”."""
from __future__ import annotations

import asyncio
import re

import flet as ft
import pytest

from mf_mobile import connect, diag
from mf_mobile import files as files_mod
from mf_mobile.saved_files import OPS, SNAPSHOT
from mf_mobile.screens import dashboard, sync_screen
from src.finance import sync
from test_saved_files import _texts
from test_v14 import _all
from test_v18 import PASSWORD
from test_v181 import _make_app, _press, _title
from test_v182 import _connect, _pc_sync

NEW_ONEDRIVE = "com.microsoft.skydrive.documents"


@pytest.fixture(autouse=True)
def no_ui_updates(monkeypatch):
    monkeypatch.setattr(ft.BaseControl, "update", lambda self: None)


@pytest.fixture()
def sent(monkeypatch):
    """Udostępnij › OneDrive › MatrixFinance › Prześlij — plik trafia do folderu komputera."""
    out = []

    async def deliver(app, name, data, mime="application/octet-stream", title=""):
        out.append((name, data, title))
        return True

    monkeypatch.setattr(files_mod, "deliver", deliver)
    return out


def _connect_new_onedrive(app, saf, folder):
    saf.authority = NEW_ONEDRIVE
    app.store.set_password(PASSWORD)
    connect.start(app, "onedrive")
    saf.open_uri = saf.put(sync.SNAPSHOT_FILE, (folder / sync.SNAPSHOT_FILE).read_bytes())
    _press(app, "Wskaż plik")


def test_new_onedrive_connects_without_ops_file_and_sends_by_share(monkeypatch, pc_folder, sent):
    app, saf = _make_app(monkeypatch, pc_mode=True)
    pc, folder = pc_folder
    _connect_new_onedrive(app, saf, folder)
    files = app.files
    assert files.connected and files.share_mode and not files.remembered(OPS)
    assert _title(app) == "Połączono (OneDrive)"  # wyjaśnienie, jak wysyłać zmiany — bez kroku 2
    assert saf.created == [] and "tylko do odczytu" in "\n".join(diag.entries(app.store))

    app.store.add_transaction("Wydatek", 9, "Jedzenie", "Karta", "Żabka")
    report = asyncio.run(files.sync())
    assert report.share == 1 and report.uploaded == 0 and not files.error(OPS)
    texts = _texts(sync_screen.build(app))
    assert "Wyślij zmiany na komputer (1)" in texts
    assert any("Udostępnij › OneDrive › MatrixFinance" in t for t in texts)

    assert asyncio.run(connect.send_by_share(app))
    name, data, title = sent[-1]
    assert re.fullmatch(r"telefon-[0-9a-f]{6}-\d{8}-\d{6}\.mfops", name) and "OneDrive" in title
    assert app.store.setting("local_ops_sent_at")

    # komputer: plik w folderze → dopisany i przeniesiony do „przetworzone” (wersja 2.3.10, bez zmian)
    (folder / name).write_bytes(data)
    result, transactions = _pc_sync(pc, folder)
    assert len(result.applied) == 1 and any(t.get("shop") == "Żabka" for t in transactions)
    assert not (folder / name).exists()
    assert [x.name for x in (folder / sync.PROCESSED_DIR).iterdir() if x.name.endswith("_" + name)]
    # telefon wczytuje nowe dane → zmiana potwierdzona
    saf.files[files.uri(SNAPSHOT)] = (folder / sync.SNAPSHOT_FILE).read_bytes()
    report = asyncio.run(files.sync())
    assert report.confirmed == 1 and app.store.pending() == []
    assert "Wszystkie zmiany są na komputerze" in _texts(sync_screen.build(app))


def test_read_only_write_switches_existing_connection_to_share(monkeypatch, pc_folder):
    app, saf = _make_app(monkeypatch, pc_mode=True)
    _, folder = pc_folder
    files = _connect(app, saf, folder)  # połączenie z wcześniejszej wersji (plik zmian wskazany)
    saf.fail_write_for = sync.ops_file_name()  # OneDrive: każdy tryb zapisu — plik tylko do odczytu
    app.store.add_transaction("Wydatek", 5, "Jedzenie", "Karta", "Lidl")
    report = asyncio.run(files.sync())  # bez wyjątku: przełączenie na „Wyślij zmiany”
    assert files.share_mode and not files.remembered(OPS) and files.connected
    assert report.share == 1
    assert "przez Udostępnij" in "\n".join(diag.entries(app.store))
    texts = _texts(sync_screen.build(app))
    assert "Wyślij zmiany na komputer (1)" in texts and "Utwórz plik zmian ponownie" not in texts
    lines = asyncio.run(files.self_test())
    assert any("wysyłany przyciskiem „Wyślij zmiany”" in x for x in lines)


def test_dashboard_send_button_shares_directly(monkeypatch, pc_folder, sent):
    app, saf = _make_app(monkeypatch, pc_mode=True)
    _, folder = pc_folder
    _connect_new_onedrive(app, saf, folder)
    app.close()
    app.store.add_transaction("Wydatek", 3, "Jedzenie", "Karta", "Biedronka")
    buttons = [c for ctl in dashboard.build(app) for c in _all(ctl)
               if isinstance(c, ft.FilledButton) and c.content == "Wyślij"]
    assert buttons
    buttons[0].on_click(None)
    assert len(sent) == 1 and sent[0][0].endswith(".mfops")


def test_old_onedrive_provider_still_uses_ops_file(monkeypatch, pc_folder):
    app, saf = _make_app(monkeypatch, pc_mode=True)
    _, folder = pc_folder
    app.store.set_password(PASSWORD)
    connect.start(app, "onedrive")  # stary dostawca (StorageAccessProvider) — zapis działał
    saf.open_uri = saf.put(sync.SNAPSHOT_FILE, (folder / sync.SNAPSHOT_FILE).read_bytes())
    _press(app, "Wskaż plik")
    assert "Krok 2 z 2" in _title(app) and not app.files.share_mode
