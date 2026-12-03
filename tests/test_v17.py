"""1.7: pełna wersja na iPhone'a — wszystkie działy programu na komputer, własny układ i operacje jak na komputerze."""
from __future__ import annotations

import asyncio
from datetime import date

import flet as ft
import pytest

from mf_mobile import forms, full_forms, manage
from mf_mobile.app import MobileApp
from mf_mobile.full_shell import SECTIONS, TAB_SECTIONS
from mf_mobile.screens import calendar_screen, reports, search, transactions
from mf_mobile.store import Store
from src.finance import accounts, analytics, ledger, storage
from test_solo_screens import _click, _field
from test_v14 import _all, _texts


@pytest.fixture(autouse=True)
def no_ui_updates(monkeypatch):
    monkeypatch.setattr(ft.BaseControl, "update", lambda self: None)


class FakePage:
    """Strona Flet bez przeglądarki: zapamiętuje okna i paski, zadania asynchroniczne uruchamia od razu."""
    web = False
    platform = None

    def __init__(self, width=390):
        self.width = width
        self.dialogs, self.controls = [], []
        self.appbar = self.navigation_bar = self.floating_action_button = None

    def update(self):
        pass

    def add(self, *controls):
        self.controls += controls

    def show_dialog(self, dialog):
        self.dialogs.append(dialog)

    def pop_dialog(self):
        pass

    def run_task(self, fn, *args):
        result = fn(*args)
        if asyncio.iscoroutine(result):
            result.close()


@pytest.fixture()
def app(monkeypatch):
    monkeypatch.setenv("MF_FULL", "1")
    store = Store()
    store.reset_all()
    store.start_solo(fresh=True)
    store.set_password("haslo-kopii")
    accounts.set_account_balance("Karta", 5000, record=False)
    a = MobileApp(FakePage())
    a.start()
    return a


def _screen_texts(app):
    return _texts(app.body.controls)


def _tap_tab(app, index):
    bar = app.page.navigation_bar
    bar.selected_index = index
    bar.on_change(type("E", (), {"control": bar})())


def _no_error(app):
    texts = _screen_texts(app)
    assert not any("Wystąpił błąd ekranu" in t for t in texts), texts[:5]
    return texts


def test_full_layout_every_section(app):
    """Każdy dział z menu programu na komputer otwiera się na iPhonie (dane puste i przykładowe)."""
    assert app.full and isinstance(app.page.navigation_bar, ft.NavigationBar)  # Android; iPhone: Cupertino
    assert len(app.page.navigation_bar.destinations) == 5  # 4 karty + „Więcej”
    for demo in (False, True):
        if demo:
            app.store.load_demo()
            app.store.start_solo(fresh=False)
        for key, *_ in SECTIONS:
            app.go_section(key)
            texts = _no_error(app)
            assert app.section_title(key) in texts or app.page.appbar is not None
        _tap_tab(app, 4)
        assert "Więcej" in _no_error(app)
    # „Więcej” zawiera wszystkie pozostałe działy
    more = _screen_texts(app)
    for key in ("goals", "recurring", "calendar", "reports", "analysis", "search", "settings", "help"):
        assert app.section_title(key) in more


def test_wide_screen_side_menu(app):
    """iPad / poziomo: menu boczne ze wszystkimi działami zamiast paska kart."""
    app.page.width = 1180
    app._on_resize()
    assert app.page.navigation_bar is None
    row = app.root.content
    rail = row.controls[0]
    assert isinstance(rail, ft.NavigationRail) and len(rail.destinations) == len(SECTIONS)
    rail.selected_index = [k for k, *_ in SECTIONS].index("reports")
    rail.on_change(type("E", (), {"control": rail})())
    assert app.current_section() == "reports" and "Bilans" not in (app.page.appbar.title.value,)
    app.page.width = 390
    app._on_resize()
    assert app.root.content is app.body and app.page.navigation_bar is not None


def test_back_from_section_returns_to_more(app):
    _tap_tab(app, 4)
    app.go_section("calendar")
    assert app.subpage == "calendar"
    app.close_subpage()
    assert app.current_section() == "more"
    app.go_tab(4)  # na Androidzie karta 4 to Cele — w pełnej wersji Cele są w „Więcej”
    assert app.current_section() == "goals"


def test_reports_match_engine(app):
    store = app.store
    store.add_transaction("Dochód", 4000, "Wynagrodzenie", "Karta", "Pensja", day=f"{store.ym}-01")
    store.add_transaction("Wydatek", 120, "Jedzenie", "Karta", "Lidl", day=f"{store.ym}-02")
    store.add_transaction("Wydatek", 80, "Jedzenie", "Gotówka", "Bazar", day=f"{store.ym}-02")
    r = store.report()
    inc, exp = analytics.get_monthly_summary(store.ym)
    assert (r["income"], r["expense"]) == (round(inc, 2), round(exp, 2)) == (4000, 200)
    assert r["balance"] == 3800 and r["active_days"] == 1 and r["max_exp"][0] == 120 and r["count"] == 3
    assert r["by_cat"] == {"Jedzenie": 200} and len(r["trend"]) == 6
    cash = store.report("Gotówka")
    assert cash["expense"] == 80 and cash["income"] == 0 and cash["trend"] == []
    name, data = store.report_txt("Gotówka")
    assert name.endswith("-Gotówka.txt") and "Konto: Gotówka" in data.decode("utf-8")
    app.view_state["reports"] = {"account": "Gotówka"}
    texts = _texts(reports.build(app))
    assert any("80,00" in t for t in texts) and "Archiwizuj miesiąc" in texts


def test_archive_keeps_reports(app):
    store = app.store
    store.add_transaction("Wydatek", 50, "Jedzenie", "Karta", "Żabka", day=f"{store.ym}-03")
    before = store.report()["expense"]
    balance = {a["name"]: a["balance"] for a in store.accounts()}["Karta"]
    full_forms.archive_month(app)
    app.page.dialogs[-1].actions[1].on_click(None)  # „Archiwizuj” w oknie potwierdzenia
    assert store.transactions() == [] and store.archived_count() == 1
    assert store.report()["expense"] == before  # raporty liczą także archiwum
    assert {a["name"]: a["balance"] for a in store.accounts()}["Karta"] == balance


def test_calendar_days_and_planned(app):
    store = app.store
    ym = store.ym
    store.add_transaction("Wydatek", 30, "Jedzenie", "Karta", "Żabka", day=f"{ym}-05")
    store.add_transaction("Dochód", 100, "Wynagrodzenie", "Karta", "Zwrot", day=f"{ym}-05")
    store.save_recurring(None, "Netflix", "Wydatek", 49, "Karta", "Miesięcznie",
                         f"{store.shift_month(1)}-10", category="Rozrywka")
    store.shift_month(-1)
    store.add_loan("Telefon na raty", 1200, 12, f"{store.shift_month(1)}-15", "Karta")
    store.shift_month(-1)
    store.shift_month(1)
    data = store.calendar()
    assert any("Netflix" in x for x in data[10].planned)
    assert any("Telefon na raty" in x for x in data[15].planned)
    store.shift_month(-1)
    data = store.calendar()
    assert data[5].spent == 30 and data[5].income == 100
    app.view_state["calendar"] = {"day": f"{ym}-05"}
    texts = _texts(calendar_screen.build(app))
    assert "Żabka" in texts and calendar_screen.selected_day(app) == f"{ym}-05"
    calendar_screen.build(app)
    app.go_section("calendar")
    app.page.floating_action_button.on_click(None)
    sheet = app.page.dialogs[-1]
    assert any("05." in t for t in _texts([sheet]))  # nowy wpis w wybranym dniu


def test_search_everywhere_opens_items(app):
    store = app.store
    store.add_transaction("Wydatek", 42.5, "Jedzenie", "Karta", "Biedronka")
    hits = store.search_all("biedr")
    assert any(h.kind == "transaction" for h in hits)
    tx = next(h for h in hits if h.kind == "transaction")
    assert "-42,50 zł" in tx.detail and "." not in tx.detail.split("·")[2]  # zapis polski
    assert tx.detail[2] == "." and tx.detail[5] == "."  # data DD.MM.RRRR
    app.view_state["search"] = {"q": "Karta"}
    texts = _texts(search.build(app))
    assert "KONTA" in texts
    for h in store.search_all("a"):
        search.open_hit(app, h.kind, h.ref)
    assert app.page.dialogs  # każde trafienie otwiera okno


def test_account_operations_like_pc(app):
    store = app.store
    store.add_account("PPK", "ppk", 1000)
    store.add_account("Konto oszcz.", "savings", 2000, rate=6)
    ppk = next(a for a in store.accounts() if a["name"] == "PPK")
    full_forms.amount_sheet(app, ppk, "external")
    sheet = app.page.dialogs[-1]
    _field(sheet, "Kwota").value = "150"
    _click(sheet, "Zapisz")
    assert {a["name"]: a["balance"] for a in store.accounts()}["PPK"] == 1150
    assert store.summary()["income"] == 0  # wpłata zewnętrzna nie jest dochodem
    sav = next(a for a in store.accounts() if a["name"] == "Konto oszcz.")
    assert store.interest_suggestion(sav) == round(2000 * 6 / 100 / 12 * 0.81, 2)
    full_forms.amount_sheet(app, sav, "interest")
    sheet = app.page.dialogs[-1]
    assert _field(sheet, "Kwota").value == "8,10"
    _click(sheet, "Zapisz")
    assert store.summary()["income"] == 8.10
    # pełna edycja: podatek, limit, majątek
    full_forms.account_edit_sheet(app, sav)
    sheet = app.page.dialogs[-1]
    _field(sheet, "Podatek").value = "0"
    _click(sheet, "Zapisz")
    assert float(accounts.get_account("Konto oszcz.")["tax_rate"]) == 0
    # kafelki operacji w karcie konta
    forms.account_actions(app, next(a for a in store.accounts() if a["name"] == "PPK"))
    titles = _texts([app.page.dialogs[-1]])
    assert "Wpłata zewnętrzna" in titles and "Auto-oszczędzanie z tego konta" in titles


def test_break_deposit_and_quiet_balance(app):
    store = app.store
    store.add_deposit("Lokata 6M", 1000, 5, 6, date.today().isoformat(), "Karta")
    assert {a["name"]: a["balance"] for a in store.accounts()}["Karta"] == 4000
    dep = next(a for a in store.accounts() if a["name"] == "Lokata 6M")
    forms.account_actions(app, dep)
    assert "Zerwij przed terminem" in _texts([app.page.dialogs[-1]])
    full_forms.break_deposit(app, dep)
    app.page.dialogs[-1].actions[1].on_click(None)
    assert {a["name"]: a["balance"] for a in store.accounts()}["Karta"] == 5000
    assert "Lokata 6M" not in [a["name"] for a in store.accounts()]
    # korekta bez wpisu w historii
    karta = next(a for a in store.accounts() if a["name"] == "Karta")
    count = len(ledger.fetch_transactions())
    forms.balance_dialog(app, karta)
    sheet = app.page.dialogs[-1]
    _field(sheet, "Rzeczywiste saldo").value = "5300"
    next(c for c in _all(sheet) if isinstance(c, ft.Switch)).value = True
    _click(sheet, "Zapisz saldo")
    assert {a["name"]: a["balance"] for a in store.accounts()}["Karta"] == 5300
    assert len(ledger.fetch_transactions()) == count


def test_loan_edit(app):
    store = app.store
    due = date.today().replace(day=28).isoformat()
    store.add_loan("Pralka", 1200, 12, due, "Karta")
    loan = next(a for a in store.accounts() if a["name"] == "Pralka")
    full_forms.loan_edit_sheet(app, loan)
    sheet = app.page.dialogs[-1]
    _field(sheet, "Liczba wszystkich rat").value = "6"
    _field(sheet, "Rata miesięczna").value = ""
    _click(sheet, "Zapisz")
    row = accounts.get_account("Pralka")
    assert int(row["term_months"]) == 6 and float(row["loan_installment"]) == 200


def test_opening_balances_without_history(app):
    store = app.store
    store.add_goal("Wakacje", 3000, "Karta", None)
    count = len(ledger.fetch_transactions())
    full_forms.opening_sheet(app)
    sheet = app.page.dialogs[-1]
    _field(sheet, "Karta").value = "1234,56"
    _field(sheet, "Cel: Wakacje").value = "500"
    _click(sheet, "Zapisz stany")
    assert {a["name"]: a["balance"] for a in store.accounts()}["Karta"] == 1234.56
    assert float(store.goals()[0]["current_amount"]) == 500
    assert len(ledger.fetch_transactions()) == count


def test_csv_export_import_roundtrip(app):
    store = app.store
    store.add_transaction("Wydatek", 25, "Jedzenie", "Karta", "Żabka", "kawa")
    store.add_transaction("Dochód", 300, "Wynagrodzenie", "Karta", "Premia")
    _, raw, n = store.csv_bytes(whole=True)
    store.reset_all()
    store.start_solo(fresh=True)
    balance = {a["name"]: a["balance"] for a in store.accounts()}["Karta"]
    full_forms.import_csv_dialog(app, raw, "transakcje.csv")
    _click(app.page.dialogs[-1], "Importuj")
    rows = store.transactions()
    assert len(rows) == n == 2 and {r["shop"] for r in rows} == {"Żabka", "Premia"}
    assert {a["name"]: a["balance"] for a in store.accounts()}["Karta"] == balance  # tylko historia


def test_json_export_restores(app):
    store = app.store
    store.add_transaction("Wydatek", 25, "Jedzenie", "Karta", "Żabka")
    name, raw = store.json_bytes()
    assert name.endswith(".json") and raw.lstrip().startswith(b"{")
    store.reset_all()
    store.restore_backup(raw, "")
    assert [t["shop"] for t in store.transactions()] == ["Żabka"]


def test_transaction_filters_envelope_and_account(app):
    store = app.store
    store.add_transaction("Wydatek", 10, "Jedzenie", "Karta", "A")
    store.add_transaction("Wydatek", 20, "Transport", "Gotówka", "B")
    assert [t["shop"] for t in store.transactions(category="Transport")] == ["B"]
    assert [t["shop"] for t in store.transactions(account="Karta")] == ["A"]
    app.view_state["transactions"] = {"search": "", "kind": "all", "category": "Jedzenie", "account": ""}
    built = transactions.build(app)
    texts = _texts(built)
    assert "A" in texts and "B" not in texts
    assert any(isinstance(c, ft.TextButton) and c.content == "Wyczyść filtry" for ctl in built for c in _all(ctl))


def test_skip_delete_confirmation(app):
    store = app.store
    uid = store.add_transaction("Wydatek", 10, "Jedzenie", "Karta", "Kiosk")
    tx = store.transactions()[0]
    store.set_skip_delete_confirm(True)
    forms.delete_transaction(app, tx)
    assert store.transaction(uid) is None  # bez okna potwierdzenia
    store.set_skip_delete_confirm(False)


def test_autosave_edit_and_account_preset(app):
    store = app.store
    store.add_account("Oszczędnościowe", "savings", 0)
    manage.autosave_sheet(app, source="Gotówka")
    sheet = app.page.dialogs[-1]
    assert _field(sheet, "Z konta").value == "Gotówka"
    _field(sheet, "Odkładaj na").value = "account:Oszczędnościowe"
    _click(sheet, "Zapisz regułę")
    rule = store.autosave_rules()[0]
    manage.autosave_sheet(app, rule)
    sheet = app.page.dialogs[-1]
    _field(sheet, "Ile procent").value = "5"
    _click(sheet, "Zapisz regułę")
    rules = store.autosave_rules()
    assert len(rules) == 1 and float(rules[0]["value"]) == 5 and rules[0]["source_account"] == "Gotówka"


def test_month_sheet(app):
    full_forms.month_sheet(app)
    sheet = app.page.dialogs[-1]
    _field(sheet, "Rok").value = "2025"
    _field(sheet, "Miesiąc").value = "03"
    _click(sheet, "Pokaż ten miesiąc")
    assert app.store.ym == "2025-03"
    _click(sheet, "Bieżący miesiąc")
    assert app.store.ym == date.today().strftime("%Y-%m")


def test_android_full_by_default_with_material_bar(monkeypatch):
    """1.8: Android też ma pełną wersję — pasek kart w stylu Androida z „Więcej”, strzałka powrotu."""
    monkeypatch.delenv("MF_FULL", raising=False)
    store = Store()
    store.reset_all()
    store.start_solo(fresh=True)
    a = MobileApp(FakePage())
    a.start()
    assert a.full and not a.ios and isinstance(a.page.navigation_bar, ft.NavigationBar)
    assert [d.label for d in a.page.navigation_bar.destinations][-1] == "Więcej"
    a.go_section("settings")
    assert isinstance(a.page.appbar.leading, ft.IconButton)  # strzałka Androida
    a.open_subpage("diag")
    assert a.subpage == "diag"
    a.close_subpage()
    assert a.subpage == "settings"  # „Wróć” z Diagnostyki — do Ustawień
    a.web = True
    a.render()
    assert isinstance(a.page.navigation_bar, ft.CupertinoNavigationBar)  # iPhone — wygląd iOS


def test_classic_layout_still_available(monkeypatch):
    """MF_FULL=0: dawny prosty układ (pasek z Celami, bez „Więcej”)."""
    monkeypatch.setenv("MF_FULL", "0")
    store = Store()
    store.reset_all()
    store.start_solo(fresh=True)
    a = MobileApp(FakePage())
    a.start()
    assert not a.full and isinstance(a.page.navigation_bar, ft.NavigationBar)
    assert [d.label for d in a.page.navigation_bar.destinations][-1] == "Cele"
    assert TAB_SECTIONS == ["dashboard", "transactions", "envelopes", "accounts"]
    storage.set_active_user_db("telefon")
