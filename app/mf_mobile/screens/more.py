"""Pełna wersja (Android, iPhone): „Więcej” — pozostałe działy programu na komputer i skróty do operacji."""

from __future__ import annotations

from typing import Any, List

import flet as ft

from mf_mobile.store import money
from mf_mobile.ui import IOS_COLORS, ios_group, ios_row, txt

COLORS = {"goals": "green", "recurring": "orange", "calendar": "red", "reports": "blue", "analysis": "purple",
          "search": "gray", "sync": "teal", "settings": "gray", "help": "indigo"}


def build(app: Any) -> List[ft.Control]:
    from mf_mobile import forms, manage
    from mf_mobile.full_shell import SECTION_INFO

    p, store = app.p, app.store
    visible = app.visible_sections()

    def row(key: str, subtitle: str = "") -> ft.Control:
        name, icon, desc = SECTION_INFO[key]
        return ios_row(p, icon, app.section_title(key), subtitle or desc, lambda e, k=key: app.go_section(k),
                       IOS_COLORS[COLORS[key]])

    out: List[ft.Control] = []
    goals = store.goals()
    saved = sum(float(g.get("current_amount") or 0) for g in goals)
    planning = [row("goals", f"{len(goals)} · odłożone {money(saved)}" if goals else "")]
    if "recurring" in visible:
        planning.append(row("recurring"))
    planning.append(row("calendar"))
    out += ios_group(p, planning, "Planowanie")
    out += ios_group(p, [row("reports"), row("analysis"), row("search")], "Raporty i analiza")

    quick = [
        ios_row(p, ft.Icons.SWAP_HORIZ, "Przelew między kontami", "", lambda e: forms.transfer_dialog(app),
                IOS_COLORS["blue"]),
        ios_row(p, ft.Icons.SAVINGS_OUTLINED, "Odłóż na oszczędności", "wolne środki i reszty z kopert",
                lambda e: forms.save_sheet(app), IOS_COLORS["green"]),
    ]
    if store.can_manage:
        quick += [
            ios_row(p, ft.Icons.EDIT_CALENDAR_OUTLINED, "Plan miesiąca", "budżety kopert w tym miesiącu",
                    lambda e: manage.month_plan_sheet(app), IOS_COLORS["orange"]),
            ios_row(p, ft.Icons.ADD_CARD, "Nowe konto, lokata lub kredyt", "", lambda e: manage.account_sheet(app),
                    IOS_COLORS["indigo"]),
            ios_row(p, ft.Icons.MAIL_OUTLINE, "Nowa koperta", "", lambda e: manage.envelope_sheet(app),
                    IOS_COLORS["purple"]),
        ]
    out += ios_group(p, quick, "Szybkie operacje")
    sync_desc = "" if store.is_solo else ("dane z komputera i zmiany z telefonu przez chmurę" if app.web
                                           else f"{app.files.place() or 'chmura'} — automatycznie")
    out += ios_group(p, [row("sync", sync_desc), row("settings"), row("help"),
                         ios_row(p, ft.Icons.MEDICAL_INFORMATION_OUTLINED, "Diagnostyka",
                                 "dziennik synchronizacji, test plików, raport", lambda e: app.open_subpage("diag"),
                                 IOS_COLORS["gray"])], "Aplikacja")
    out.append(txt("Wszystkie działy programu na komputer — także bez komputera. Dane zostają na tym urządzeniu; "
                   "chroni je zaszyfrowana kopia zapasowa.", 12, p.muted, text_align=ft.TextAlign.CENTER))
    return out
