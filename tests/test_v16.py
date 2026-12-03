"""1.6: budżet inny w każdym miesiącu, plan miesiąca, odkładanie na oszczędności (także z komputerem)."""
from __future__ import annotations

import uuid
from datetime import date

import flet as ft
import pytest

from mf_mobile import forms, manage
from mf_mobile.screens import dashboard, envelopes as envelopes_screen
from mf_mobile.store import Store, month_from, month_in
from src.finance import accounts, envelopes, goals, ledger, storage, sync
from test_screens import StubApp
from test_solo_screens import _click, _field
from test_v14 import _texts

PASSWORD = "haslo-sync"


@pytest.fixture(autouse=True)
def no_ui_updates(monkeypatch):
    monkeypatch.setattr(ft.BaseControl, "update", lambda self: None)


@pytest.fixture()
def app():
    s = Store()
    s.reset_all()
    s.start_solo(fresh=True)
    s.set_password("haslo-kopii")
    accounts.set_account_balance("Karta", 5000, record=False)
    accounts.add_account("Oszczędnościowe", 0.0, account_kind="savings")
    with storage.open_user_db(write=True) as conn:
        conn.execute("UPDATE categories SET limit_amount = 0")
        conn.execute("UPDATE categories SET limit_amount = 900 WHERE name = 'Jedzenie'")
    s.add_envelope("Miasto", 50, False)
    return StubApp(s)


def _env(store, name):
    return next(e for e in store.envelopes(only_active=False) if e["name"] == name)


def test_month_names():
    assert month_in("2026-12") == "w grudniu 2026" and month_in("2026-09") == "we wrześniu 2026"
    assert month_from("2027-01") == "od stycznia 2027"


def test_month_plan_sheet_only_this_month(app):
    """Miasto zwykle 50 zł, w styczniu 100 zł (zaplanowane wyjście) — tylko w styczniu."""
    store = app.store
    store.ym = "2027-01"
    manage.month_plan_sheet(app)
    sheet = app.shown[-1]
    assert _field(sheet, "Zmiany zapisz").value == "only"
    _field(sheet, "Miasto").value = "100"
    _field(sheet, "Miasto").on_change(None)
    assert any("Budżety razem 1 000,00 zł" in t for t in _texts([sheet]))
    _click(sheet, "Zapisz plan")
    jan = _env(store, "Miasto")
    assert jan["budget"] == 100 and jan["budget_scope"] == "only"
    store.ym = "2027-02"
    assert _env(store, "Miasto")["budget"] == 50
    store.ym = "2027-01"
    assert any("tylko w tym m-cu" in t for t in _texts(envelopes_screen.build(app)))
    # wpisanie zwykłej kwoty usuwa wyjątek miesiąca
    manage.month_plan_sheet(app)
    _field(app.shown[-1], "Miasto").value = "50"
    _click(app.shown[-1], "Zapisz plan")
    assert _env(store, "Miasto")["budget_scope"] == "default"


def test_envelope_sheet_change_from_month_keeps_past(app):
    store = app.store
    store.ym = "2027-03"
    manage.envelope_sheet(app, _env(store, "Jedzenie"))
    sheet = app.shown[-1]
    assert _field(sheet, "Budżet ").label == "Budżet w marcu 2027"
    assert _field(sheet, "Zmiana budżetu").value == "from"
    _field(sheet, "Budżet ").value = "1000"
    _click(sheet, "Zapisz")
    assert _env(store, "Jedzenie")["budget"] == 1000
    store.ym = "2027-02"
    assert _env(store, "Jedzenie")["budget"] == 900  # wcześniejsze miesiące bez zmian
    store.ym = "2027-07"
    assert _env(store, "Jedzenie")["budget"] == 1000


def test_save_sheet_after_month_end(app):
    """Koniec miesiąca: wolne środki i reszta ze zwykłych kopert -> konto oszczędnościowe; wszystko się zgadza."""
    store = app.store
    store.ym = "2026-10"
    store.add_transaction("Dochód", 4000, "Wynagrodzenie", "Karta", "Pensja", day="2026-10-01")
    store.add_transaction("Wydatek", 300, "Jedzenie", "Karta", "Lidl", day="2026-10-05")
    s = store.summary()
    assert s["unallocated"] == 4000 - 950
    forms.save_sheet(app)
    sheet = app.shown[-1]
    assert _field(sheet, "Wolne środki").value == "3050,00"
    assert _field(sheet, "Jedzenie").value == "600,00" and _field(sheet, "Miasto").value == "50,00"
    _field(sheet, "Jedzenie").value = "700"
    _click(sheet, "Odłóż")
    assert _field(sheet, "Jedzenie").error  # więcej, niż zostało
    _field(sheet, "Jedzenie").value = "600"
    _click(sheet, "Odłóż")
    s = store.summary()
    assert s["saved"] == 3700 and abs(s["unallocated"]) < 0.01
    assert _env(store, "Jedzenie")["remaining"] == 0
    assert {a["name"]: a["balance"] for a in store.accounts()}["Oszczędnościowe"] == 3700
    assert any("odłożono na oszczędności" in t for t in _texts(envelopes_screen.build(app)))
    assert dashboard.build(app)


def test_transfer_from_flexible_envelope(app):
    """Prąd ↻ 100 zł/mies.: w grudniu 200 zł — 150 zł przelewam na oszczędności, 50 zł przechodzi dalej."""
    store = app.store
    store.ym = "2026-11"
    store.add_envelope("Prąd", 100, True, "2026-11")
    store.ym = "2026-12"
    forms.transfer_dialog(app, "Karta", "Gotówka")
    sheet = app.shown[-1]
    assert not _field(sheet, "Z koperty").visible
    dst = _field(sheet, "Na konto")
    dst.value = "Oszczędnościowe"
    dst.on_select(None)
    assert _field(sheet, "Z koperty").visible
    _field(sheet, "Z koperty").value = "Prąd"
    _field(sheet, "Kwota").value = "150"
    _click(sheet, "Przelej")
    assert _env(store, "Prąd")["remaining"] == 50
    store.ym = "2027-01"
    assert _env(store, "Prąd")["carried"] == 50
    # okno „odłóż” z koperty elastycznej pokazuje, ile przejdzie dalej
    store.ym = "2026-12"
    forms.save_sheet(app, "Prąd")
    field = _field(app.shown[-1], "Prąd (elastyczna)")
    field.value = "20"
    field.on_change(None)
    assert "przejdzie 30,00 zł" in field.helper


def test_save_requires_target(app):
    store = app.store
    with storage.open_user_db(write=True) as conn:
        conn.execute("DELETE FROM accounts WHERE name = 'Oszczędnościowe'")
    forms.save_sheet(app)
    assert app.toasts and app.toasts[-1][1] is True
    assert store.saving_targets() == []


def test_saving_from_phone_reaches_pc(tmp_path):
    """Z komputerem: „odłóż” na telefonie trafia na komputer jako jedna operacja (te same wpisy)."""
    pc = uuid.uuid4().hex
    storage.init_user_db(storage.set_active_user_db(pc), 3000, 100)
    accounts.add_account("Oszczędnościowe", 0.0, account_kind="savings")
    goals.add_piggy_bank("Wakacje", 3000, "Karta")
    ym = date.today().strftime("%Y-%m")  # (Store() przełącza bazę na telefon — nie wołamy go tu)
    with storage.open_user_db(write=True) as conn:
        conn.execute("UPDATE categories SET limit_amount = 600 WHERE name = 'Jedzenie'")
    sync.set_sync_setting(sync.SET_PASSWORD, PASSWORD)
    folder = tmp_path / "OneDrive"
    sync.sync_folder_now(folder)

    storage.set_active_user_db("telefon")
    phone = Store()
    phone.reset_all()
    phone = Store()
    phone.import_snapshot((folder / sync.SNAPSHOT_FILE).read_bytes(), PASSWORD)
    assert not phone.is_solo
    phone.save_leftovers("Karta", "acc:Oszczędnościowe", 100, {"Jedzenie": 200})
    goal = phone.goals()[0]
    phone.save_leftovers("Karta", f"goal:{goal['id']}", 50)
    pending = phone.pending()
    assert len(pending) == 2 and all(p["op"] == "savings.save" for p in pending)
    phone_state = (phone.summary()["saved"], _env(phone, "Jedzenie")["remaining"],
                   {a["name"]: round(a["balance"], 2) for a in phone.accounts()})
    assert phone_state[0] == 350
    name, data = phone.ops_file()
    (folder / name).write_bytes(data)
    phone.mark_sent()

    storage.set_active_user_db(pc)
    result = sync.sync_folder_now(folder)
    assert len(result.applied) == 2 and not result.rejected
    s = envelopes.get_budget_summary(ym)
    food = {e["name"]: e for e in envelopes.get_envelope_overview(ym)}["Jedzenie"]
    pc_state = (s["saved"], food["remaining"],
                {a["name"]: round(a["balance"], 2) for a in accounts.get_accounts_overview()})
    assert pc_state == phone_state
    assert float(goals.get_all_piggy_banks()[0]["current_amount"]) == 50
    assert len([t for t in ledger.fetch_transactions() if str(t["linked_group_id"] or "").startswith("sav")]) == 3


def test_autosave_expense_percent_sheet(app):
    """Reguła „procent każdego wydatku”: 10% zakupu trafia na konto oszczędnościowe."""
    store = app.store
    manage.autosave_sheet(app)
    sheet = app.shown[-1]
    mode = _field(sheet, "Rodzaj")
    mode.value = "expense_percent"
    mode.on_select(None)
    _field(sheet, "Ile procent").value = "10"
    _field(sheet, "Odkładaj na").value = "account:Oszczędnościowe"
    _click(sheet, "Zapisz regułę")
    rule = store.autosave_rules()[0]
    assert rule["mode"] == "expense_percent" and "10% każdego wydatku" in rule["text"]
    store.add_transaction("Wydatek", 200, "Jedzenie", "Karta", "Lidl")
    assert {a["name"]: a["balance"] for a in store.accounts()}["Oszczędnościowe"] == 20
    assert store.summary()["saved"] == 20
