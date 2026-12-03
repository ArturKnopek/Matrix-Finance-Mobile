"""
„Program na komputerze” dla testu na emulatorze: ten sam silnik (app/src), własna baza i folder synchronizacji.

    python3 tools/pc_sim.py KATALOG init HASŁO   # baza komputera + MatrixFinance.mfsync w KATALOG/folder
    python3 tools/pc_sim.py KATALOG sync         # jak „Synchronizuj teraz” na komputerze: przyjmuje pliki
                                                 # telefon-*.mfops z folderu i zapisuje nowe MatrixFinance.mfsync

Wynik (JSON w ostatniej linii): przyjęte / odrzucone operacje, przetworzone pliki i transakcje z bazy komputera.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

WORK = Path(sys.argv[1]).resolve()
CMD = sys.argv[2] if len(sys.argv) > 2 else "sync"
os.environ["HOME"] = str(WORK / "home")
os.environ["USERPROFILE"] = str(WORK / "home")
os.environ["MATRIX_FINANCE_HOME"] = str(WORK / "dane")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from src.finance import envelopes, goals, ledger, storage, sync  # noqa: E402

FOLDER = WORK / "folder"
USER = "komputer"


def main() -> None:
    (WORK / "home").mkdir(parents=True, exist_ok=True)
    db = storage.set_active_user_db(USER)
    if CMD == "init":
        storage.init_user_db(db, 3000, 100)
        goals.add_piggy_bank("Wakacje", 4000, "Karta")
        food = next(c for c in envelopes.get_all_categories_data() if c["name"] == "Jedzenie")
        envelopes.update_category(int(food["id"]), "Jedzenie", 900)  # koperta z budżetem — widać ją w telefonie
        sync.set_sync_setting(sync.SET_PASSWORD, sys.argv[3])
        sync.set_sync_setting(sync.SET_FOLDER, str(FOLDER))
    result = sync.sync_folder_now(FOLDER)
    print(json.dumps({
        "applied": len(result.applied), "rejected": len(result.rejected), "processed": result.processed_files,
        "skipped": result.skipped_files, "summary": result.summary(),
        "snapshot": str(FOLDER / sync.SNAPSHOT_FILE),
        "transactions": [{"amount": float(t["amount"]), "shop": t.get("shop") or "", "category": t.get("category")}
                         for t in map(dict, ledger.fetch_transactions())],
    }, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
