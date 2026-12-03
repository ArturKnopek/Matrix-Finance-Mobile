"""Pełna wersja: Raporty — jak zakładka Raporty na komputerze (bilans, efektywność, trend, TOP, druk, CSV, TXT,
archiwum)."""

from __future__ import annotations

from typing import Any, List

import flet as ft

from mf_mobile.screens.analysis import _short, bar
from mf_mobile.store import money, month_label
from mf_mobile.ui import IOS_COLORS, bold, card, dropdown, ios_group, ios_row, meter, section, txt

ALL = "__all__"
TOP_N = 6


def _line(p: Any, label: str, value: str, color: str) -> ft.Row:
    return ft.Row([txt(label, 14, p.muted, expand=True), bold(value, 15, color, no_wrap=True)])


def build(app: Any) -> List[ft.Control]:
    from mf_mobile import full_forms

    p, store = app.p, app.store
    state = app.view_state.setdefault("reports", {"account": ALL})
    names = store.account_filter_names()
    if state["account"] != ALL and state["account"] not in names:
        state["account"] = ALL
    account = "" if state["account"] == ALL else state["account"]
    s = store.report(account)

    def change(e: Any) -> None:
        state["account"] = e.control.value or ALL
        app.render()

    acc = dropdown(p, "Konto", [("Wszystkie konta", ALL)] + [(n, n) for n in names], state["account"], dense=True)
    acc.on_select = change
    out: List[ft.Control] = [acc]

    rate = "—" if s["rate"] is None else f"{s['rate']:.1f}%".replace(".", ",")
    out.append(section(p, "Bilans"))
    out.append(card(p, ft.Column([
        _line(p, "Przychody", money(s["income"]), p.positive if s["income"] else p.text),
        _line(p, "Wydatki", money(s["expense"]), p.negative if s["expense"] else p.text),
        _line(p, "Bilans", money(s["balance"], signed=True), p.positive if s["balance"] >= 0 else p.negative),
        _line(p, "Zmiana vs poprzedni miesiąc", money(s["delta"], signed=True),
              p.positive if s["delta"] >= 0 else p.negative),
        _line(p, "Stopa oszczędności", rate, p.positive if (s["rate"] or 0) >= 20 else p.warning),
    ], spacing=10)))

    mx = s["max_exp"]
    out.append(section(p, "Efektywność"))
    out.append(card(p, ft.Column([
        ft.Row([txt("Zużycie przychodów", 14, p.muted, expand=True),
                bold(f"{min(s['ratio'], 999):.0f}%", 15, p.negative if s["ratio"] > 100 else p.text)]),
        meter(p, s["ratio"]),
        _line(p, "Średnio dziennie", money(s["daily"]), p.text),
        _line(p, "Dni z wydatkami", str(s["active_days"]), p.text),
        _line(p, "Największy wydatek", f"{money(mx[0])}" if mx else "—", p.text),
        *([txt(f"{mx[1]} ({mx[2][8:10]}.{mx[2][5:7]})", 12, p.muted, text_align=ft.TextAlign.RIGHT)] if mx else []),
        _line(p, "Liczba wpisów", str(s["count"]), p.text),
    ], spacing=10)))

    if s["trend"]:
        top = max([max(t["income"], t["expense"]) for t in s["trend"]] + [1.0])
        rows: List[ft.Control] = []
        for t in s["trend"]:
            r = (t["income"] - t["expense"]) / t["income"] * 100 if t["income"] > 0 else None
            rows.append(ft.Column([
                ft.Row([bold(_short(t["ym"]), 13, p.accent if t["ym"] == store.ym else p.text, expand=True),
                        txt(f"−{money(t['expense'])}" if t["expense"] else "—", 12, p.negative),
                        txt(f"+{money(t['income'])}" if t["income"] else "—", 12, p.positive),
                        txt("" if r is None else f"{r:.0f}%", 12, p.muted, width=40, text_align=ft.TextAlign.RIGHT)],
                       spacing=8),
                bar(p, t["expense"], top, p.negative, 8),
            ], spacing=4))
        out.append(section(p, "Trend 6 miesięcy"))
        out.append(card(p, ft.Column(rows, spacing=10)))

    for title, data in (("TOP koperty", s["by_cat"]), ("TOP sklepy / opisy", s["by_shop"])):
        out.append(section(p, title))
        top_items = sorted(data.items(), key=lambda x: x[1], reverse=True)[:TOP_N]
        if not top_items:
            out.append(card(p, txt("Brak wydatków.", 13, p.muted)))
            continue
        total = sum(data.values()) or 1.0
        out.append(card(p, ft.Column([ft.Column([
            ft.Row([txt(f"{i}. {name}", 14, p.text, expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                    txt(f"{value / total * 100:.0f}%", 12, p.muted), bold(money(value), 14, p.text)], spacing=8),
            bar(p, value, top_items[0][1], p.accent, 6)], spacing=4)
            for i, (name, value) in enumerate(top_items, 1)], spacing=10)))

    out.append(section(p, f"Eksport — {month_label(store.ym)}"))
    rows = [
        ios_row(p, ft.Icons.PRINT_OUTLINED, "Raport do druku / PDF",
                "otwórz w Safari › Udostępnij › Drukuj" if getattr(app, "web", False) else "otwórz › Drukuj / PDF",
                lambda e: app.page.run_task(full_forms.export_report, app), IOS_COLORS["blue"]),
        ios_row(p, ft.Icons.DESCRIPTION_OUTLINED, "Raport tekstowy (.txt)",
                "konto: " + (account or "wszystkie"),
                lambda e: app.page.run_task(full_forms.export_txt, app, account), IOS_COLORS["gray"]),
        ios_row(p, ft.Icons.TABLE_VIEW_OUTLINED, "Transakcje miesiąca (CSV)", "do Excela / Numbers",
                lambda e: app.page.run_task(full_forms.export_csv, app, False), IOS_COLORS["green"]),
        ios_row(p, ft.Icons.TABLE_CHART_OUTLINED, "Wszystkie transakcje (CSV)", "",
                lambda e: app.page.run_task(full_forms.export_csv, app, True), IOS_COLORS["green"]),
    ]
    if store.can_manage:
        archived = store.archived_count()
        rows.append(ios_row(p, ft.Icons.ARCHIVE_OUTLINED, "Archiwizuj miesiąc",
                            "wpisy znikną z listy, zostaną w raportach" + (f" · w archiwum: {archived}"
                                                                          if archived else ""),
                            lambda e: full_forms.archive_month(app), IOS_COLORS["orange"]))
    out += ios_group(p, rows)
    return out
