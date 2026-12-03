"""
Pełna wersja (iPhone / iPad): operacje programu na komputer, których nie ma w prostszej wersji na Androida —
wpłata zewnętrzna, odsetki, zerwanie lokaty, pełna edycja konta i kredytu, auto-oszczędzanie z konta,
stany początkowe, import CSV, eksport JSON / TXT, archiwizacja miesiąca, wybór miesiąca roboczego.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Callable, Dict, List, Optional

import flet as ft

from mf_mobile.forms import _error, _sheet
from mf_mobile.manage import _num, _pl, date_row, toggle
from mf_mobile.store import MONTHS_PL, money, month_label, parse_money, today_iso
from mf_mobile.ui import bold, dropdown, field, primary_button, secondary_button, txt

# =============================================================================
# Miesiąc roboczy
# =============================================================================


def month_sheet(app: Any) -> None:
    p, store = app.p, app.store
    y, m = store.ym.split("-")
    this_year = date.today().year
    years = [str(v) for v in range(this_year + 2, min(int(y), this_year) - 11, -1)]
    if y not in years:
        years.append(y)
    year = dropdown(p, "Rok", [(v, v) for v in years], y)
    month = dropdown(p, "Miesiąc", [(n.capitalize(), f"{i:02d}") for i, n in enumerate(MONTHS_PL, 1)], m)

    def go(ym: str) -> None:
        app.close()
        store.ym = ym
        app.render()

    app.show(_sheet(app, "Miesiąc roboczy", [
        txt(f"Teraz: {month_label(store.ym)}. Kalendarz, koperty, transakcje i raporty pokazują wybrany miesiąc.",
            13, p.muted),
        ft.Row([year, month], spacing=10),
        primary_button(p, "Pokaż ten miesiąc", lambda e: go(f"{year.value}-{month.value}"), ft.Icons.CHECK),
        secondary_button(p, "Bieżący miesiąc", lambda e: go(date.today().strftime("%Y-%m")), ft.Icons.TODAY)]))


# =============================================================================
# Konta — operacje jak na komputerze
# =============================================================================

def account_tiles(app: Any, account: Dict[str, Any], go: Callable) -> List[ft.Control]:
    from mf_mobile import manage

    p = app.p
    info = account.get("kind")
    tiles: List[ft.Control] = []

    def tile(icon: Any, title: str, subtitle: str, fn: Callable, color: Optional[str] = None) -> None:
        tiles.append(ft.ListTile(leading=ft.Icon(icon, color=color or p.accent), title=txt(title),
                                 subtitle=txt(subtitle, 12, p.muted) if subtitle else None, on_click=go(fn)))

    if getattr(info, "liability", False):
        tile(ft.Icons.EDIT_CALENDAR_OUTLINED, "Zmień ratę, termin lub liczbę rat", "",
             lambda: loan_edit_sheet(app, account))
        tile(ft.Icons.EDIT_OUTLINED, "Edytuj (nazwa, bank)", "", lambda: account_edit_sheet(app, account))
        tile(ft.Icons.ARCHIVE_OUTLINED, "Zamknij (po spłacie)", "", lambda: manage.close_account_sheet(app, account),
             p.negative)
        return tiles
    if getattr(info, "has_term", False):
        tile(ft.Icons.EDIT_OUTLINED, "Edytuj (nazwa, bank, odnawianie)", "", lambda: account_edit_sheet(app, account))
        tile(ft.Icons.CONTENT_CUT, "Zerwij przed terminem", "kapitał wraca bez odsetek",
             lambda: break_deposit(app, account), p.negative)
        return tiles
    if getattr(info, "valuation", False):
        tile(ft.Icons.SHOW_CHART, "Wycena", "aktualna wartość inwestycji", lambda: manage.valuation_sheet(app, account))
    if getattr(info, "has_rate", False):
        tile(ft.Icons.PERCENT, "Dopisz odsetki / zysk", "dochód w kopercie „Odsetki i zyski”",
             lambda: amount_sheet(app, account, "interest"))
    if getattr(info, "retirement", False):
        tile(ft.Icons.WORK_OUTLINE, "Wpłata zewnętrzna", "np. pracodawca lub państwo do PPK — nie jest dochodem",
             lambda: amount_sheet(app, account, "external"))
    tile(ft.Icons.SAVINGS_OUTLINED, "Auto-oszczędzanie z tego konta", "% wpływów, % wydatków, dopełnianie",
         lambda: manage.autosave_sheet(app, source=account["name"]))
    tile(ft.Icons.EDIT_OUTLINED, "Edytuj konto", "nazwa, bank, oprocentowanie, podatek, limit",
         lambda: account_edit_sheet(app, account))
    tile(ft.Icons.ARCHIVE_OUTLINED, "Zamknij konto", "", lambda: manage.close_account_sheet(app, account), p.negative)
    return tiles


def amount_sheet(app: Any, account: Dict[str, Any], mode: str) -> None:
    """Odsetki / zysk albo wpłata zewnętrzna (PPK) — kwota, data, opis."""
    p, store = app.p, app.store
    state = {"day": today_iso()}
    suggestion = store.interest_suggestion(account) if mode == "interest" else 0.0
    value = field(p, "Kwota", _pl(suggestion) if suggestion else "", keyboard_type=ft.KeyboardType.NUMBER,
                  suffix=txt("zł", 16, p.muted), text_size=22, autofocus=True)
    note = field(p, "Opis (opcjonalnie)")
    title = {"interest": "Odsetki / zysk", "external": "Wpłata zewnętrzna"}[mode]
    hint = {"interest": "Zapisze się jako dochód w kopercie „Odsetki i zyski”." + (
        f" Podpowiedź: miesięczne odsetki netto z oprocentowania {money(suggestion)}." if suggestion else ""),
        "external": "Np. wpłata pracodawcy lub państwa do PPK — zwiększa saldo, ale nie jest dochodem budżetu."}[mode]

    def save(e: Any) -> None:
        v = parse_money(value.value or "")
        if v is None or v <= 0:
            return _error(app, value, "Podaj kwotę większą od zera")
        app.close()
        fn = store.record_interest if mode == "interest" else store.external_contribution
        app.run_action(lambda: fn(account["name"], v, state["day"], note.value or ""),
                       f"{title}: {money(v)} › {account['name']}")

    app.show(_sheet(app, f"{title}: {account['name']}", [
        txt(f"Saldo: {money(float(account['balance']))}", 14, p.muted), value, note,
        date_row(app, "Data", state, "day"), txt(hint, 12, p.muted),
        primary_button(p, "Zapisz", save, ft.Icons.CHECK)]))


def break_deposit(app: Any, account: Dict[str, Any]) -> None:
    store = app.store
    target = account.get("linked_account") or "konto powiązane"
    app.confirm(f"Zerwać „{account['name']}”?",
                f"Kapitał {money(float(account['balance']))} wróci na {target} BEZ odsetek. Lokata zostanie zamknięta.",
                lambda: app.toast(store.break_deposit(account["name"])), yes="Zerwij")


def account_edit_sheet(app: Any, account: Dict[str, Any]) -> None:
    """Edycja konta jak na komputerze: pola zależne od rodzaju."""
    p, store = app.p, app.store
    info = account.get("kind")
    name = field(p, "Nazwa", account["name"])
    institution = field(p, "Bank / instytucja", account.get("institution") or "")
    has_rate = bool(getattr(info, "has_rate", False)) or bool(getattr(info, "liability", False))
    rate = field(p, "Oprocentowanie (% w skali roku)", _pl(float(account.get("interest_rate") or 0)),
                 keyboard_type=ft.KeyboardType.NUMBER, suffix=txt("%", 16, p.muted), visible=has_rate)
    tax = field(p, "Podatek od odsetek (%)", _pl(float(account.get("tax_rate") if account.get("tax_rate") is not None
                                                       else 19)),
                keyboard_type=ft.KeyboardType.NUMBER, suffix=txt("%", 16, p.muted),
                visible=bool(getattr(info, "has_rate", False)))
    retirement = bool(getattr(info, "retirement", False))
    limit = field(p, "Roczny limit wpłat (IKE / IKZE)", _pl(float(account.get("yearly_limit") or 0)),
                  keyboard_type=ft.KeyboardType.NUMBER, suffix=txt("zł", 16, p.muted), visible=retirement)
    networth, r_networth = toggle(app, "Wliczaj do majątku", bool(account.get("include_in_net_worth", True)))
    renew, r_renew = toggle(app, "Odnawiaj automatycznie (kapitalizacja odsetek)", bool(account.get("auto_renew")))
    r_renew.visible = bool(getattr(info, "has_term", False))

    def save(e: Any) -> None:
        if not (name.value or "").strip():
            return _error(app, name, "Podaj nazwę")
        fields: Dict[str, Any] = {"institution": institution.value or ""}
        if has_rate:
            r = _num(rate.value or "0")
            if r is None or r < 0:
                return _error(app, rate, "Podaj oprocentowanie")
            fields["interest_rate"] = r
        if tax.visible:
            t = _num(tax.value or "0")
            if t is None or not 0 <= t <= 100:
                return _error(app, tax, "Podatek 0–100%")
            fields["tax_rate"] = t
        if retirement:
            lim = _num(limit.value or "0")
            if lim is None or lim < 0:
                return _error(app, limit, "Podaj limit (0 = bez limitu)")
            fields["yearly_limit"] = lim
        fields["include_in_net_worth"] = 1 if networth.value else 0
        if r_renew.visible:
            fields["auto_renew"] = 1 if renew.value else 0
        app.close()
        app.run_action(lambda: store.update_account_details(account["name"], name.value or "", **fields),
                       f"Zapisano: {name.value}")

    app.show(_sheet(app, f"Edycja: {account['name']}", [
        txt(getattr(info, "label", ""), 13, p.muted), name, institution, rate, tax, limit, r_networth, r_renew,
        txt("Zmiana nazwy zmienia ją też w historii, celach i zleceniach.", 12, p.muted),
        primary_button(p, "Zapisz", save, ft.Icons.CHECK)]))


def loan_edit_sheet(app: Any, account: Dict[str, Any]) -> None:
    """Kredyt / raty: liczba wszystkich rat, najbliższa rata, kwota raty, konto spłaty, oprocentowanie."""
    from src.finance import loans

    p, store = app.p, app.store
    st = account.get("loan") or loans.loan_status(account)
    state = {"due": (st["next_due"] or date.today()).isoformat()}
    count = field(p, f"Liczba wszystkich rat (zapłacono {st['paid']})", str(st["installments"] or ""),
                  keyboard_type=ft.KeyboardType.NUMBER)
    payment = field(p, "Rata miesięczna (puste = wyliczona)", _pl(st["payment"]) if st["payment"] else "",
                    keyboard_type=ft.KeyboardType.NUMBER, suffix=txt("zł", 16, p.muted))
    rate = field(p, "Oprocentowanie (%; 0 = raty 0%)", _pl(st["rate"]), keyboard_type=ft.KeyboardType.NUMBER,
                 suffix=txt("%", 16, p.muted))
    liquid = store.account_names(liquid_only=True)
    pay_from = dropdown(p, "Raty płacone z konta", [(a, a) for a in liquid],
                        st["pay_from"] if st["pay_from"] in liquid else (liquid[0] if liquid else None))

    def save(e: Any) -> None:
        n = int(_num(count.value or "") or 0)
        if n <= 0:
            return _error(app, count, "Podaj liczbę rat")
        pay = _num(payment.value or "") if (payment.value or "").strip() else None
        if (payment.value or "").strip() and (pay is None or pay <= 0):
            return _error(app, payment, "Niepoprawna rata")
        r = _num(rate.value or "0")
        if r is None or r < 0:
            return _error(app, rate, "Podaj oprocentowanie")
        app.close()
        result = {"booked": 0}

        def run() -> None:
            result["booked"] = store.update_loan(account["name"], n, state["due"], pay, pay_from.value or "", r)

        if app.run_action(run):
            msg = f"Zapisano: {account['name']}."
            if result["booked"]:
                msg += f" Zaksięgowano zaległe raty: {result['booked']}."
            app.toast(msg)

    app.show(_sheet(app, f"Raty: {account['name']}", [
        txt(f"Do spłaty {money(st['remaining'])} · zapłacono {st['paid']} rat", 14, p.muted),
        count, date_row(app, "Najbliższa rata", state, "due"), payment, rate, pay_from,
        txt("Rata księguje się sama w dniu płatności (wydatek w kopercie rat + spłata długu).", 12, p.muted),
        primary_button(p, "Zapisz", save, ft.Icons.CHECK)]))


# =============================================================================
# Stany początkowe
# =============================================================================

def opening_sheet(app: Any) -> None:
    """Salda wszystkich kont i stany celów naraz — bez wpisów w historii (jak „Ustaw salda” na komputerze)."""
    p, store = app.p, app.store
    accounts = [a for a in store.accounts()]
    goals = store.goals()
    acc_fields = {a["name"]: field(p, a["name"], _pl(float(a["balance"])), keyboard_type=ft.KeyboardType.NUMBER,
                                   suffix=txt("zł", 16, p.muted), dense=True) for a in accounts}
    goal_fields = {g["id"]: field(p, f"Cel: {g['name']}", _pl(float(g.get("current_amount") or 0)),
                                  keyboard_type=ft.KeyboardType.NUMBER, suffix=txt("zł", 16, p.muted), dense=True)
                   for g in goals}

    def save(e: Any) -> None:
        balances: Dict[str, float] = {}
        amounts: Dict[int, float] = {}
        for nm, f in acc_fields.items():
            v = parse_money(f.value or "")
            if v is None:
                return _error(app, f, "Niepoprawna kwota")
            balances[nm] = v
        for g_id, f in goal_fields.items():
            v = parse_money(f.value or "")
            if v is None or v < 0:
                return _error(app, f, "Kwota 0 lub więcej")
            amounts[g_id] = v
        app.close()
        result = {"n": 0}

        def run() -> None:
            result["n"] = store.set_opening_balances(balances, amounts)

        if app.run_action(run):
            app.toast(f"Ustawiono stany początkowe: {result['n']} zmian (bez wpisów w historii).")

    controls: List[ft.Control] = [
        txt("Wpisz stany z banku i portfela. Zapiszą się BEZ wpisów w historii — jak przy zakładaniu programu. "
            "Kredyty: saldo ujemne (np. -12 000).", 12, p.muted),
        *acc_fields.values()]
    if goal_fields:
        controls.append(bold("Cele", 14, p.text))
        controls += list(goal_fields.values())
    controls.append(primary_button(p, "Zapisz stany", save, ft.Icons.CHECK))
    app.show(_sheet(app, "Stany początkowe", controls))


# =============================================================================
# Dane: eksport / import / archiwum
# =============================================================================

async def export_csv(app: Any, whole: bool) -> None:
    from mf_mobile.screens.settings import export_csv as run

    await run(app, whole)


async def export_report(app: Any) -> None:
    from mf_mobile.screens.settings import export_report as run

    await run(app)


async def export_txt(app: Any, account: str = "") -> None:
    from mf_mobile.files import deliver

    name, data = app.store.report_txt(account)
    if await deliver(app, name, data, "text/plain", "Raport miesiąca (TXT)"):
        app.toast("Raport tekstowy gotowy.")


async def export_json(app: Any) -> None:
    from mf_mobile.files import deliver

    name, data = app.store.json_bytes()
    if await deliver(app, name, data, "application/json", "Dane Matrix Finance (JSON)"):
        app.toast("Wyeksportowano dane (JSON, bez szyfrowania — przechowuj ostrożnie).")


async def import_csv(app: Any) -> None:
    from mf_mobile.screens.backup_screen import _read_picked

    files = await app.picker.pick_files(dialog_title="Plik CSV z transakcjami", with_data=True)
    if not files:
        return
    f = files[0]
    raw = _read_picked(f)
    if not raw:
        app.toast("Nie udało się odczytać pliku.", error=True)
        return
    import_csv_dialog(app, raw, f.name or "plik.csv")


def import_csv_dialog(app: Any, raw: bytes, name: str) -> None:
    p, store = app.p, app.store
    balances, r_balances = toggle(app, "Zmieniaj salda kont (nowe wpisy). Wyłączone — tylko historia (archiwum).")

    def do(e: Any) -> None:
        app.close()
        result: Dict[str, Any] = {}

        def run() -> None:
            result["n"], result["errors"] = store.import_csv(raw, bool(balances.value))

        if app.run_action(run):
            msg = f"Zaimportowano {result['n']} wpisów z {name}."
            if result["errors"]:
                msg += f" Pominięto: {len(result['errors'])} ({result['errors'][0]})."
            app.toast(msg, error=bool(result["errors"]) and not result["n"])

    app.show(_sheet(app, "Import CSV", [
        txt(f"Plik: {name}", 13, p.muted),
        txt("Format jak eksport CSV (data; typ; kategoria; konto; sklep; kwota; opis). Importuje wydatki i dochody; "
            "przelewy są pomijane.", 12, p.muted),
        r_balances, primary_button(p, "Importuj", do, ft.Icons.UPLOAD_FILE)]))


def archive_month(app: Any) -> None:
    store = app.store
    app.confirm("Archiwizować miesiąc?",
                f"Wpisy z {month_label(store.ym)} znikną z listy transakcji, ale zostaną w raportach i podsumowaniach. "
                "Salda się nie zmienią.",
                lambda: app.toast(f"Zarchiwizowano wpisów: {store.archive_month()}."), yes="Archiwizuj",
                danger=False)


__all__ = ["month_sheet", "account_tiles", "amount_sheet", "account_edit_sheet", "loan_edit_sheet", "opening_sheet",
           "export_csv", "export_report", "export_txt", "export_json", "import_csv", "archive_month"]
