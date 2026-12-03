"""Pełna wersja: szukaj wszędzie — transakcje ze wszystkich miesięcy, konta, koperty, cele i stałe płatności."""

from __future__ import annotations

from typing import Any, Dict, List

import flet as ft

from mf_mobile.ui import IOS_COLORS, empty, field, ios_group, ios_row, txt

KINDS: Dict[str, tuple] = {
    "account": ("Konta", ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED, "blue"),
    "envelope": ("Koperty", ft.Icons.MAIL_OUTLINE, "purple"),
    "goal": ("Cele", ft.Icons.SAVINGS_OUTLINED, "green"),
    "recurring": ("Stałe płatności", ft.Icons.EVENT_REPEAT, "orange"),
    "transaction": ("Transakcje", ft.Icons.RECEIPT_LONG_OUTLINED, "gray"),
}


def open_hit(app: Any, kind: str, ref: Any) -> None:
    from mf_mobile import forms, manage
    from src.finance import ledger

    store = app.store
    if kind == "transaction":
        row = ledger.get_transaction_by_id(int(ref))
        if not row:
            app.toast("Tego wpisu już nie ma.", error=True)
            return
        tx = ledger.describe_entry(row)
        (forms.transaction_sheet if tx["type"] in ("Wydatek", "Dochód") else forms.transaction_details)(app, tx)
    elif kind == "account":
        acc = next((a for a in store.accounts() if a["name"] == ref), None)
        forms.account_actions(app, acc) if acc else app.toast("Konto jest zamknięte.", error=True)
    elif kind == "envelope":
        env = next((e for e in store.envelopes(only_active=False) if e["id"] == ref), None)
        forms.envelope_actions(app, env) if env else app.toast("Nie ma tej koperty.", error=True)
    elif kind == "goal":
        goal = next((g for g in store.goals() if g["id"] == ref), None)
        forms.goal_actions(app, goal) if goal else app.toast("Nie ma tego celu.", error=True)
    elif kind == "recurring":
        item = next((r for r in store.recurring() if r["id"] == ref), None)
        if item and store.can_manage:
            manage.recurring_actions(app, item)
        else:
            app.toast("Stałe płatności zmieniasz w programie na komputerze.", error=True)


def build(app: Any) -> List[ft.Control]:
    p, store = app.p, app.store
    state = app.view_state.setdefault("search", {"q": ""})
    query = field(p, "Czego szukasz? (sklep, kwota, konto, koperta, cel…)", state["q"], prefix_icon=ft.Icons.SEARCH,
                  autofocus=not state["q"])

    def run(e: Any = None) -> None:
        state["q"] = (query.value or "").strip()
        app.render()

    query.on_submit = run
    out: List[ft.Control] = [ft.Row([ft.Container(query, expand=True),
                                     ft.IconButton(icon=ft.Icons.ARROW_FORWARD, icon_color=p.accent,
                                                   tooltip="Szukaj", on_click=run)])]
    if not state["q"]:
        out.append(empty(p, "Wpisz np. „Biedronka”, „120” albo nazwę konta.\nSzukam we wszystkich miesiącach.",
                         ft.Icons.SEARCH))
        return out
    hits = store.search_all(state["q"])
    if not hits:
        out.append(empty(p, f"Nic nie znaleziono dla „{state['q']}”.", ft.Icons.SEARCH_OFF))
        return out
    out.append(txt(f"Wyniki: {len(hits)}", 12, p.muted))
    for kind, (title, icon, color) in KINDS.items():
        rows = [ios_row(p, icon, h.title, h.detail, lambda e, k=h.kind, r=h.ref: open_hit(app, k, r),
                        IOS_COLORS[color]) for h in hits if h.kind == kind]
        if rows:
            out += ios_group(p, rows, title)
    return out
