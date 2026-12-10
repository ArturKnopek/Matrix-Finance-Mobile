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
    with pytest.raises(FilesError, match="tylko do odczytu"):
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


def test_read_only_file_shows_recreate_button_and_regular_write_skips_readback(monkeypatch, pc_folder):
    from mf_mobile import connect
    from mf_mobile.screens import sync_screen
    from test_saved_files import _texts
    from test_v181 import _actions, _title

    app, saf = _make_app(monkeypatch, pc_mode=True)
    _, folder = pc_folder
    files = _connect(app, saf, folder)
    saf.fail_write_for = sync.ops_file_name()
    with pytest.raises(FilesError):
        asyncio.run(files.sync(force=True))
    texts = _texts(sync_screen.build(app))
    assert "Utwórz plik zmian ponownie" in texts
    assert any("tylko do odczytu" in t for t in texts) and not any("PlatformException" in t for t in texts)
    assert "EBADF" in "\n".join(diag.entries(app.store))  # pełny tekst zostaje w dzienniku
    # „Utwórz plik zmian ponownie” → krok pliku zmian dla dysku pliku z komputera (OneDrive: Udostępnij + wskazanie)
    connect.recreate_ops(app)
    assert _title(app) == "Plik zmian telefonu — od nowa" and "Utwórz plik" in _actions(app)
    # zapis do zwykłego pliku (rozszerzenie samo obcina) — bez odczytu kontrolnego zaraz po zapisie
    saf.fail_write_for = ""
    saf.write_result = {"size": 1, "mode": "wt", "regular": True, "truncated": False, "fd": "plik, zapis", "tried": ""}
    reads = []
    real_read = saf.read

    async def counting_read(uri):
        reads.append(uri)
        return await real_read(uri)

    saf.read = counting_read
    asyncio.run(files.sync(upload_only=True, force=True))
    assert files.uri(OPS) not in reads and not files.error(OPS)
    line = [e for e in diag.entries(app.store) if "ops: zapisano" in e][-1]
    assert "tryb wt [plik, zapis]" in line
