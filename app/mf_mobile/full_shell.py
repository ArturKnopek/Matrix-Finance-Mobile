"""
Pełna wersja (iPhone / iPad — aplikacja z przeglądarki): wszystkie działy programu na komputer i własny wygląd.

  * iPhone: pasek kart w stylu iOS — Pulpit, Transakcje, Koperty, Konta i „Więcej” (Cele, Automaty, Kalendarz,
    Raporty, Analiza, Szukaj, Kopia, Ustawienia, Pomoc), duże tytuły ekranów, listy grupowane jak w Ustawieniach iOS;
  * szeroki ekran (iPad, telefon poziomo): menu boczne ze wszystkimi działami — jak menu programu na komputer.

Wersja na Androida ma swój dotychczasowy, prostszy układ (MobileApp bez pełnej wersji).
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Tuple

import flet as ft

from mf_mobile.store import month_label
from mf_mobile.ui import bold, txt

# (klucz, nazwa, ikona, opis) — kolejność jak w menu programu na komputer
SECTIONS: List[Tuple[str, str, Any, str]] = [
    ("dashboard", "Pulpit", ft.Icons.SPACE_DASHBOARD_OUTLINED, "najważniejsze liczby miesiąca"),
    ("transactions", "Transakcje", ft.Icons.RECEIPT_LONG_OUTLINED, "lista, filtry, edycja"),
    ("envelopes", "Koperty", ft.Icons.MAIL_OUTLINE, "budżety, plan miesiąca, odkładanie"),
    ("accounts", "Konta", ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED, "salda, lokaty, kredyty, przelewy"),
    ("goals", "Cele", ft.Icons.SAVINGS_OUTLINED, "postęp, wpłaty i wypłaty, plan miesięczny"),
    ("recurring", "Automaty", ft.Icons.EVENT_REPEAT, "stałe płatności i automatyczne odkładanie"),
    ("calendar", "Kalendarz", ft.Icons.CALENDAR_MONTH_OUTLINED, "wydatki dzień po dniu, terminy płatności"),
    ("reports", "Raporty", ft.Icons.ASSESSMENT_OUTLINED, "bilans, trend, TOP, druk, CSV, TXT, archiwum"),
    ("analysis", "Analiza i doradca", ft.Icons.INSIGHTS, "prognoza, tempo wydatków, wskazówki"),
    ("search", "Szukaj wszędzie", ft.Icons.SEARCH, "transakcje, konta, koperty, cele, płatności"),
    ("sync", "Kopia zapasowa", ft.Icons.BACKUP_OUTLINED, "zaszyfrowana kopia w Plikach / OneDrive"),
    ("settings", "Ustawienia", ft.Icons.SETTINGS_OUTLINED, "motyw, miesiąc, PIN, stany początkowe, dane"),
    ("help", "Pomoc", ft.Icons.HELP_OUTLINE, "co gdzie jest i jak działa"),
]
SECTION_INFO: Dict[str, Tuple[str, Any, str]] = {k: (n, i, d) for k, n, i, d in SECTIONS}
TAB_SECTIONS = ["dashboard", "transactions", "envelopes", "accounts"]  # dolny pasek (+ „Więcej”)
MORE_TAB = 4
MONTH_SECTIONS = {"dashboard", "transactions", "envelopes", "calendar", "reports", "analysis"}
WIDE_AT = 900  # px — od tej szerokości menu boczne zamiast paska kart
CONTENT_MAX = 860  # px — szerokość treści na dużym ekranie


class FullShell:
    """Domieszka do MobileApp: nawigacja i wygląd pełnej wersji (iPhone / iPad)."""

    page: ft.Page
    tab: int
    subpage: Optional[str]

    # ------------------------------------------------------------------ stan

    def section_title(self, key: str) -> str:
        if key == "sync":
            return "Kopia zapasowa" if self.store.is_solo else "Synchronizacja"  # type: ignore[attr-defined]
        if key == "more":
            return "Więcej"
        if key == "diag":
            return "Diagnostyka"
        return SECTION_INFO.get(key, (key.capitalize(), None, ""))[0]

    def current_section(self) -> str:
        if self.subpage:
            return self.subpage
        return TAB_SECTIONS[self.tab] if self.tab < len(TAB_SECTIONS) else "more"

    def is_wide(self) -> bool:
        width = getattr(self.page, "width", None)
        try:
            return float(width or 0) >= WIDE_AT
        except (TypeError, ValueError):
            return False

    def visible_sections(self) -> List[str]:
        """Działy dostępne w tym trybie pracy (z komputerem: zarządzanie zostaje na komputerze)."""
        keys = [k for k, *_ in SECTIONS]
        if not self.store.can_manage:  # type: ignore[attr-defined]
            keys.remove("recurring")
        return keys

    def go_section(self, key: str) -> None:
        self._parent = None
        if key in TAB_SECTIONS:
            self.subpage = None
            self.tab = TAB_SECTIONS.index(key)
        else:
            self.subpage = key
            if self.tab < len(TAB_SECTIONS) and self.is_wide():
                self.tab = MORE_TAB
        self.render()  # type: ignore[attr-defined]

    def _on_resize(self, e: Any = None) -> None:
        wide = self.is_wide()
        if wide != getattr(self, "_was_wide", None):
            self._was_wide = wide
            self.render()  # type: ignore[attr-defined]

    # ------------------------------------------------------------------ rysowanie

    def _render_full(self) -> None:
        from mf_mobile.screens import (accounts, analysis, backup_screen, calendar_screen, dashboard, diag_screen,
                                       envelopes, goals, help_screen, more, recurring_screen, reports, search,
                                       settings, sync_screen, transactions)

        store = self.store  # type: ignore[attr-defined]
        key = self.current_section()
        if key == "recurring" and not store.can_manage:
            key, self.subpage = "more", None
        wide = self.is_wide()
        self._was_wide = wide
        builders: Dict[str, Callable[[Any], List[ft.Control]]] = {
            "dashboard": dashboard.build, "transactions": transactions.build, "envelopes": envelopes.build,
            "accounts": accounts.build, "goals": goals.build, "recurring": recurring_screen.build,
            "calendar": calendar_screen.build, "reports": reports.build, "analysis": analysis.build,
            "search": search.build, "sync": backup_screen.build if store.is_solo else sync_screen.build,
            "settings": settings.build, "help": help_screen.build, "more": more.build, "diag": diag_screen.build,
        }
        top_level = key in TAB_SECTIONS or key == "more" or wide
        title = self.section_title(key)
        self.page.appbar = self._full_appbar(title, back=not top_level)
        self.page.navigation_bar = None if wide else self._full_navbar()
        self.page.floating_action_button = self._full_fab(key)
        controls: List[ft.Control] = []
        if top_level:
            controls.append(self._large_title(title))
        if key in MONTH_SECTIONS:
            controls.append(self._month_pill())
        controls += builders[key](self)
        self.body.controls = controls  # type: ignore[attr-defined]
        self._layout(wide)

    def _layout(self, wide: bool) -> None:
        body = self.body  # type: ignore[attr-defined]
        p = self.p  # type: ignore[attr-defined]
        if not wide:
            body.padding = ft.Padding.only(left=16, right=16, top=4, bottom=110)
            self.root.content = body  # type: ignore[attr-defined]
            return
        width = float(getattr(self.page, "width", 0) or 0)
        rail_w = 240
        side = max(20.0, (width - rail_w - CONTENT_MAX) / 2)
        body.padding = ft.Padding.only(left=side, right=side, top=8, bottom=96)
        self.root.content = ft.Row([self._rail(), ft.VerticalDivider(width=1, color=p.border),  # type: ignore
                                    ft.Container(content=body, expand=True)], spacing=0, expand=True)

    def _rail(self) -> ft.NavigationRail:
        p = self.p  # type: ignore[attr-defined]
        keys = self.visible_sections()
        current = self.current_section()
        selected = keys.index(current) if current in keys else None

        def change(e: Any) -> None:
            self.go_section(keys[int(e.control.selected_index)])

        return ft.NavigationRail(
            selected_index=selected, extended=True, min_extended_width=240, bgcolor=p.bg, scrollable=True,
            indicator_color=p.accent_deep, on_change=change,
            leading=ft.Container(ft.Column([bold("MATRIX", 14, p.accent), txt("Finance", 12, p.muted)], spacing=0),
                                 padding=ft.Padding.only(left=8, top=12, bottom=8)),
            selected_label_text_style=ft.TextStyle(color=p.accent, weight=ft.FontWeight.BOLD),
            unselected_label_text_style=ft.TextStyle(color=p.text),
            destinations=[ft.NavigationRailDestination(
                icon=ft.Icon(SECTION_INFO[k][1], color=p.muted), selected_icon=ft.Icon(SECTION_INFO[k][1],
                                                                                         color=p.accent),
                label=self.section_title(k)) for k in keys])

    @property
    def ios(self) -> bool:
        """Wygląd iOS (iPhone / iPad — aplikacja z przeglądarki); Android — pasek i strzałka w stylu Androida."""
        return bool(getattr(self, "web", False))

    def _full_navbar(self) -> ft.Control:
        p = self.p  # type: ignore[attr-defined]
        items = [(SECTION_INFO[k][0], SECTION_INFO[k][1]) for k in TAB_SECTIONS] + [("Więcej", ft.Icons.MORE_HORIZ)]
        selected = self.tab if not self.subpage else MORE_TAB
        if self.subpage in TAB_SECTIONS:
            selected = TAB_SECTIONS.index(self.subpage)

        def change(e: Any) -> None:
            self.subpage = None
            self._parent = None
            self.tab = int(e.control.selected_index)
            self.render()  # type: ignore[attr-defined]

        if not self.ios:
            return ft.NavigationBar(
                selected_index=selected, bgcolor=p.panel, indicator_color=p.accent_deep, on_change=change,
                destinations=[ft.NavigationBarDestination(icon=icon, selected_icon=ft.Icon(icon, color=p.accent),
                                                          label=label) for label, icon in items])
        return ft.CupertinoNavigationBar(
            selected_index=selected, bgcolor=p.panel, active_color=p.accent, inactive_color=p.muted, icon_size=26,
            border=ft.Border(top=ft.BorderSide(1, p.border)), on_change=change,
            destinations=[ft.NavigationBarDestination(icon=icon, label=label) for label, icon in items])

    def _full_appbar(self, title: str, back: bool) -> ft.AppBar:
        p = self.p  # type: ignore[attr-defined]
        store = self.store  # type: ignore[attr-defined]
        actions: List[ft.Control] = []
        if not back:
            actions.append(ft.IconButton(icon=ft.Icons.SEARCH, icon_color=p.accent, tooltip="Szukaj wszędzie",
                                         on_click=lambda e: self.go_section("search")))
            pending = len(store.pending())
            remind = store.is_solo and self.backup_reminder()  # type: ignore[attr-defined]
            badge = None
            if pending and not store.is_solo:
                badge = ft.Badge(label=str(pending), bgcolor=p.warning, text_color=p.on_accent)
            elif remind:
                badge = ft.Badge(label="!", bgcolor=p.warning, text_color=p.on_accent)
            actions.append(ft.IconButton(
                icon=ft.Icons.BACKUP_OUTLINED if store.is_solo else ft.Icons.SYNC,
                icon_color=p.warning if badge else p.accent, badge=badge,
                tooltip=self.section_title("sync"), on_click=lambda e: self.go_section("sync")))
        leading = None
        if back and self.ios:
            leading = ft.TextButton(content=ft.Row([ft.Icon(ft.Icons.ARROW_BACK_IOS_NEW, size=18, color=p.accent),
                                                    txt("Wróć", 16, p.accent)], spacing=2, tight=True),
                                    on_click=lambda e: self.close_subpage())  # type: ignore[attr-defined]
        elif back:
            leading = ft.IconButton(icon=ft.Icons.ARROW_BACK, icon_color=p.text, tooltip="Wróć",
                                    on_click=lambda e: self.close_subpage())  # type: ignore[attr-defined]
        return ft.AppBar(title=bold(title, 17, p.text) if back else bold("Matrix Finance", 15, p.accent),
                         center_title=self.ios or not back, bgcolor=p.bg, actions=actions, leading=leading,
                         leading_width=96 if self.ios else 56, automatically_imply_leading=False)

    def _large_title(self, title: str) -> ft.Control:
        p = self.p  # type: ignore[attr-defined]
        return ft.Container(bold(title, 32, p.text), padding=ft.Padding.only(top=2, bottom=0))

    def _month_pill(self) -> ft.Control:
        p = self.p  # type: ignore[attr-defined]
        ym = self.store.ym  # type: ignore[attr-defined]
        return ft.Container(
            content=ft.Row([
                ft.IconButton(icon=ft.Icons.CHEVRON_LEFT, icon_color=p.accent, tooltip="Poprzedni miesiąc",
                              on_click=lambda e: self.shift_month(-1)),  # type: ignore[attr-defined]
                ft.Container(bold(month_label(ym), 15, p.text, text_align=ft.TextAlign.CENTER), expand=True,
                             on_click=lambda e: self.month_picker()),
                ft.IconButton(icon=ft.Icons.CHEVRON_RIGHT, icon_color=p.accent, tooltip="Następny miesiąc",
                              on_click=lambda e: self.shift_month(1)),  # type: ignore[attr-defined]
            ], spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            bgcolor=p.panel, border_radius=ft.BorderRadius.all(22), border=ft.Border.all(1, p.border), height=44)

    def month_picker(self) -> None:
        """Miesiąc roboczy: wybór roku i miesiąca (jak w Ustawieniach na komputerze)."""
        from mf_mobile.full_forms import month_sheet

        month_sheet(self)

    def _full_fab(self, key: str) -> Optional[ft.FloatingActionButton]:
        from mf_mobile import forms

        p = self.p  # type: ignore[attr-defined]
        store = self.store  # type: ignore[attr-defined]

        def fab(icon: Any, tooltip: str, on_click: Callable) -> ft.FloatingActionButton:
            return ft.FloatingActionButton(icon=icon, bgcolor=p.accent, foreground_color=p.on_accent,
                                           tooltip=tooltip, on_click=on_click, shape=ft.CircleBorder())

        if key in ("dashboard", "transactions", "envelopes"):
            return fab(ft.Icons.ADD, "Nowy wydatek", lambda e: forms.transaction_sheet(self))
        if key == "calendar":
            from mf_mobile.screens.calendar_screen import selected_day

            return fab(ft.Icons.ADD, "Nowa transakcja w tym dniu",
                       lambda e: forms.transaction_sheet(self, preset_date=selected_day(self)))
        if key == "accounts":
            return fab(ft.Icons.SWAP_HORIZ, "Przelew", lambda e: forms.transfer_dialog(self))
        if key == "goals" and store.can_manage:
            from mf_mobile import manage

            return fab(ft.Icons.ADD, "Nowy cel", lambda e: manage.goal_sheet(self))
        return None
