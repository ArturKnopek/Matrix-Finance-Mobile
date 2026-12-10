"""1.8.3: OneDrive — zapis w trybie, który naprawdę działa (EBADF w 1.8.2), i odczyt mimo nieudanego zapisu."""
from __future__ import annotations

import asyncio

import flet as ft
import pytest

from mf_mobile import diag
from mf_mobile.saved_files import OPS, SNAPSHOT, FilesError
from src.finance import sync
from test_v181 import _make_app
from test_v182 import _connect, _pc_sync


@pytest.fixture(autouse=True)
def no_ui_updates(monkeypatch):
    monkeypatch.setattr(ft.BaseControl, "update", lambda self: None)


def test_failed_ops_write_still_reads_pc_data(monkeypatch, pc_folder):
    app, saf = _make_app(monkeypatch, pc_mode=True)
    pc, folder = pc_folder
    files = _connect(app, saf, folder)
    first = app.store.snapshot_at
    # komputer zapisał nowe dane, a zapis pliku zmian w telefonie się nie udaje (jak EBADF w 1.8.2)
    _pc_sync(pc, folder)
    saf.files[files.uri(SNAPSHOT)] = (folder / sync.SNAPSHOT_FILE).read_bytes()
    app.store.add_transaction("Wydatek", 12, "Jedzenie", "Karta", "Lidl")
    saf.fail_write_for = sync.ops_file_name()
    with pytest.raises(FilesError, match="EBADF"):
        asyncio.run(files.sync())
    assert app.store.snapshot_at and app.store.snapshot_at >= first
    log = "\n".join(diag.entries(app.store))
    assert "dane z komputera wczytane" in log.split("BŁĄD zapis")[-1]  # odczyt PO nieudanym zapisie
    assert app.store.pending()  # zmiana czeka — nie została oznaczona jako wysłana
    assert files.error(OPS) and not files.error(SNAPSHOT)
    # zapis znów działa → zmiana trafia do pliku, błąd znika
    saf.fail_write_for = ""
    report = asyncio.run(files.sync())
    assert report.uploaded == 1 and not files.error(OPS)


def test_write_mode_is_logged(monkeypatch, pc_folder):
    app, saf = _make_app(monkeypatch, pc_mode=True)
    _, folder = pc_folder
    files = _connect(app, saf, folder)
    saf.write_result = {"size": 1, "mode": "w", "truncated": True,
                        "tried": "wt: FileNotFoundException: Unsupported mode"}
    asyncio.run(files.sync(force=True))
    line = [e for e in diag.entries(app.store) if "ops: zapisano" in e][-1]
    assert "tryb w" in line and "obcięto starą końcówkę" in line and "wt: FileNotFoundException" in line
