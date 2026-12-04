"""Testy na izolowanym katalogu danych (nigdy nie dotykają prawdziwych danych)."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

_HOME = tempfile.mkdtemp(prefix="mf_mobile_tests_")
os.environ["HOME"] = _HOME
os.environ["USERPROFILE"] = _HOME
os.environ["MATRIX_FINANCE_HOME"] = str(Path(_HOME) / "dane")

APP = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))


import pytest  # noqa: E402

PC_SYNC_PASSWORD = "haslo-sync"


@pytest.fixture()
def pc_folder(tmp_path):
    """„Komputer”: własna baza i folder synchronizacji (np. Dysk Google na komputerze) z plikiem MatrixFinance.mfsync."""
    import uuid

    from mf_mobile.store import PHONE_USER
    from src.finance import goals, storage, sync

    pc = uuid.uuid4().hex
    storage.init_user_db(storage.set_active_user_db(pc), 3000, 100)
    goals.add_piggy_bank("Wakacje", 4000, "Karta")
    sync.set_sync_setting(sync.SET_PASSWORD, PC_SYNC_PASSWORD)
    folder = tmp_path / "Mój dysk" / "MatrixFinance"
    sync.sync_folder_now(folder)
    storage.set_active_user_db(PHONE_USER)
    return pc, folder
