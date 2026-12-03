"""Pełna wersja: kalendarz miesiąca — wydatki dzień po dniu, stałe płatności i raty, terminy lokat, szczegóły dnia."""

from __future__ import annotations

import calendar
from datetime import date
from typing import Any, List

import flet as ft

from mf_mobile import forms
from mf_mobile.store import money
from mf_mobile.ui import amount, bold, card, ios_group, ios_row, IOS_COLORS, txt

WEEKDAYS = ["Pn", "Wt", "Śr", "Cz", "Pt", "So", "Nd"]
DAYS = ["poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota", "niedziela"]


def selected_day(app: Any) -> str:
    """Wybrany dzień oglądanego miesiąca (ISO): zapamiętany, dziś albo 1. dzień miesiąca."""
    ym = app.store.ym
    state = app.view_state.setdefault("calendar", {})
    day = state.get("day") or ""
    if day[:7] == ym:
        return day
    today = date.today()
    return today.isoformat() if today.strftime("%Y-%m") == ym else f"{ym}-01"


def _short(value: float) -> str:
    if value >= 10000:
        return f"{value / 1000:.0f}k"
    if value >= 1000:
        return f"{value / 1000:.1f}k".replace(".", ",")
    return f"{value:.0f}"


def build(app: Any) -> List[ft.Control]:
    p, store = app.p, app.store
    ym = store.ym
    y, m = map(int, ym.split("-"))
    data = store.calendar()
    chosen = selected_day(app)
    today = date.today().isoformat()
    top = max([d.spent for d in data.values()] + [1.0])

    def pick(iso: str) -> None:
        app.view_state.setdefault("calendar", {})["day"] = iso
        app.render()

    def cell(day: int) -> ft.Control:
        info = data[day]
        iso = f"{ym}-{day:02d}"
        level = min(1.0, info.spent / top) if info.spent else 0.0
        bg = p.panel if not level else ft.Colors.with_opacity(0.18 + 0.6 * level, p.negative)
        marks: List[ft.Control] = []
        if info.planned:
            marks.append(ft.Container(width=6, height=6, bgcolor=p.warning, border_radius=ft.BorderRadius.all(3)))
        if info.events:
            marks.append(ft.Container(width=6, height=6, bgcolor=IOS_COLORS["blue"], border_radius=ft.BorderRadius.all(3)))
        if info.income:
            marks.append(ft.Container(width=6, height=6, bgcolor=p.positive, border_radius=ft.BorderRadius.all(3)))
        selected = iso == chosen
        return ft.Container(
            content=ft.Column([
                bold(str(day), 14, p.accent if iso == today else p.text),
                txt(_short(info.spent) if info.spent else "", 10, p.text),
                ft.Row(marks, spacing=2, alignment=ft.MainAxisAlignment.CENTER, height=6),
            ], spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER, alignment=ft.MainAxisAlignment.CENTER),
            expand=True, height=58, bgcolor=bg, border_radius=ft.BorderRadius.all(10),
            border=ft.Border.all(2, p.accent) if selected else ft.Border.all(1, p.border),
            on_click=lambda e, d=iso: pick(d), ink=True)

    weeks = calendar.Calendar(firstweekday=0).monthdayscalendar(y, m)
    grid: List[ft.Control] = [ft.Row([ft.Container(txt(w, 12, p.muted, text_align=ft.TextAlign.CENTER), expand=True)
                                      for w in WEEKDAYS], spacing=4)]
    for week in weeks:
        grid.append(ft.Row([cell(d) if d else ft.Container(expand=True, height=58) for d in week], spacing=4))
    spent = sum(d.spent for d in data.values())
    income = sum(d.income for d in data.values())
    out: List[ft.Control] = [
        ft.Row([txt(f"wydano {money(spent)}", 13, p.negative if spent else p.muted, expand=True),
                txt(f"wpłynęło {money(income)}", 13, p.positive if income else p.muted)]),
        card(p, ft.Column(grid, spacing=4), padding=8),
        ft.Row([ft.Container(width=8, height=8, bgcolor=p.warning, border_radius=ft.BorderRadius.all(4)),
                txt("płatność / rata", 11, p.muted),
                ft.Container(width=8, height=8, bgcolor=IOS_COLORS["blue"], border_radius=ft.BorderRadius.all(4)),
                txt("koniec lokaty", 11, p.muted),
                ft.Container(width=8, height=8, bgcolor=p.positive, border_radius=ft.BorderRadius.all(4)),
                txt("wpływ", 11, p.muted)], spacing=6, wrap=True),
    ]

    d = date.fromisoformat(chosen)
    info = data[d.day]
    out.append(ft.Row([bold(f"{DAYS[d.weekday()].capitalize()}, {d:%d.%m.%Y}", 16, p.text, expand=True),
                       txt(f"−{money(info.spent)}" if info.spent else "", 13, p.negative),
                       txt(f"+{money(info.income)}" if info.income else "", 13, p.positive)], spacing=8))
    entries = store.day_entries(chosen)
    if entries:
        rows = []
        for t in entries:
            rows.append(ft.ListTile(
                title=txt(t.get("shop") or t.get("description") or t["kind_label"], 14, p.text, max_lines=1,
                          overflow=ft.TextOverflow.ELLIPSIS),
                subtitle=txt(f"{t.get('category') or t['kind_label']} · {t.get('account_type')}", 12, p.muted,
                             max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                trailing=amount(p, t["signed_amount"], 14, signed=True), dense=True,
                content_padding=ft.Padding.symmetric(horizontal=8),
                on_click=lambda e, tx=t: _open(app, tx)))
        out.append(card(p, ft.Column(rows, spacing=0), padding=4))
    else:
        out.append(txt("Brak wpisów tego dnia.", 13, p.muted))
    plan_rows = [ios_row(p, ft.Icons.EVENT_REPEAT, item, "zaplanowane", color=p.warning) for item in info.planned]
    plan_rows += [ios_row(p, ft.Icons.EVENT_AVAILABLE, item, "termin", color=IOS_COLORS["blue"]) for item in info.events]
    if plan_rows:
        out += ios_group(p, plan_rows, "Zaplanowane na ten dzień")
    out.append(ft.FilledButton(content="Dodaj wpis w tym dniu", icon=ft.Icons.ADD, height=46,
                               on_click=lambda e: forms.transaction_sheet(app, preset_date=chosen),
                               style=ft.ButtonStyle(bgcolor=p.accent, color=p.on_accent,
                                                    shape=ft.RoundedRectangleBorder(radius=12))))
    return out


def _open(app: Any, tx: dict) -> None:
    if tx["type"] in ("Wydatek", "Dochód"):
        forms.transaction_sheet(app, tx)
    else:
        forms.transaction_details(app, tx)
