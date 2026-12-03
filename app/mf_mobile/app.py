"""Szkielet aplikacji: nawigacja, pasek górny, przełączanie ekranów, okna i komunikaty."""

from __future__ import annotations

import logging
import asyncio
import os
import traceback
from typing import Any, Callable, List, Optional

import flet as ft

from mf_mobile import MOBILE_VERSION
from mf_mobile.full_shell import MORE_TAB, FullShell
from mf_mobile.store import Store, month_label
from mf_mobile.theme import Palette, flet_theme, palette
from mf_mobile.ui import bold, txt

log = logging.getLogger(__name__)

TABS = [
    ("Pulpit", ft.Icons.SPACE_DASHBOARD_OUTLINED, ft.Icons.SPACE_DASHBOARD),
    ("Transakcje", ft.Icons.RECEIPT_LONG_OUTLINED, ft.Icons.RECEIPT_LONG),
    ("Koperty", ft.Icons.MAIL_OUTLINE, ft.Icons.MAIL),
    ("Konta", ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED, ft.Icons.ACCOUNT_BALANCE_WALLET),
    ("Cele", ft.Icons.SAVINGS_OUTLINED, ft.Icons.SAVINGS),
]
MONTH_TABS = {0, 1, 2}  # ekrany zależne od miesiąca
BACKUP_DELAY = 15  # s — zapis do zapamiętanych plików po serii zmian (kilka zmian = jeden zapis)
SYNC_EVERY = 120  # s — z komputerem: odczyt danych z komputera i zapis zmian, gdy aplikacja jest na ekranie
RESUME_SYNC_AFTER = 5  # s poza aplikacją, po których przy powrocie od razu synchronizujemy
LOCK_AFTER = 60  # s poza aplikacją, po których wymagany jest PIN


class MobileApp(FullShell):
    def __init__(self, page: ft.Page) -> None:
        self.page = page
        self.store = Store()
        self.p: Palette = palette(self.store.theme)
        self.tab = 0
        self.subpage: Optional[str] = None  # "sync" | "settings" | "recurring" | "welcome"
        self.view_state: dict = {}  # filtry ekranów (np. wyszukiwanie transakcji)
        self.picker = ft.FilePicker()  # jednorazowy wybór / zapis pliku (ręcznie)
        self.share = ft.Share()  # systemowe „Udostępnij” — ręczna wysyłka pliku (np. do OneDrive)
        self.clipboard = ft.Clipboard()
        self.urls = ft.UrlLauncher()
        from mf_mobile.config import is_web
        from mf_mobile.saved_files import SavedFiles

        self.web = is_web()
        # pełna wersja (wszystkie działy programu na komputer): iPhone / iPad i Android; MF_FULL=0 — dawny prosty układ
        self.full = self.web or os.environ.get("MF_FULL", "1") != "0"
        self._parent: Optional[str] = None  # podstrona, do której wraca „Wróć” (np. Diagnostyka › Synchronizacja)
        self.files = SavedFiles(self.store, self._new_saf())
        self._sync_lock = asyncio.Lock()
        self.sync_status = ""  # komunikat ostatniego automatycznego zapisu / odczytu
        self._backup_scheduled = False
        self._files_warned = False
        self.locked = self.store.has_pin  # blokada PIN-em przy starcie
        self._hidden_at: Optional[float] = None
        self._due_checked = None  # dzień ostatniego księgowania zaległych płatności (bez komputera)
        self._storage_warned = False
        self.body = self._new_body()
        self.root = ft.SafeArea(content=self.body, expand=True)
        self._screen_key: Optional[tuple] = None

    @staticmethod
    def _new_body() -> ft.ListView:
        return ft.ListView(expand=True, spacing=12, padding=ft.Padding.only(left=14, right=14, top=6, bottom=96))

    # ================================================================ start / motyw

    def start(self) -> None:
        page = self.page
        page.title = "Matrix Finance"
        page.padding = 0
        page.spacing = 0
        page.theme_mode = ft.ThemeMode.DARK
        self.apply_theme(self.store.theme, render=False)
        page.add(self.root)
        page.on_app_lifecycle_state_change = self._on_lifecycle
        if self.full:
            page.on_resize = self._on_resize
        if not self.store.has_data:
            self.subpage = "welcome"
        self.render()
        if self.can_auto_sync():
            self._diag("start aplikacji — synchronizacja")
            self.background_sync(upload_only=False, quiet=True)
        if not self.web and self.files.available:
            page.run_task(self._sync_loop)

    def _diag(self, text: str) -> None:
        from mf_mobile import diag

        diag.log(self.store, text)

    async def _sync_loop(self) -> None:
        """Z komputerem: co 2 minuty (gdy aplikacja jest na ekranie) wczytuje nowe dane i zapisuje zmiany."""
        while True:
            await asyncio.sleep(SYNC_EVERY)
            if self._hidden_at is not None or self.store.is_solo or not self.can_auto_sync():
                continue
            self._diag("co 2 minuty — synchronizacja")
            await self._sync_task(False, True, False, False)

    def _on_lifecycle(self, e: Any) -> None:
        """Po powrocie do aplikacji (po ponad minucie) — blokada PIN-em; nowy dzień — zaległe płatności."""
        import time

        state = getattr(e, "state", None)
        if state in (ft.AppLifecycleState.HIDE, ft.AppLifecycleState.PAUSE):
            if self._hidden_at is None:
                self._hidden_at = time.monotonic()
                if self.can_auto_sync() and (self.store.pending() if not self.store.is_solo
                                             else self.store.backup_needed):
                    self._diag("wyjście z aplikacji — zapis zmian od razu")
                    self.page.run_task(self._sync_task, True, True, False, False)
        elif state in (ft.AppLifecycleState.SHOW, ft.AppLifecycleState.RESUME):
            if self._hidden_at is None:
                return  # SHOW i RESUME przychodzą razem — reagujemy raz
            away = time.monotonic() - self._hidden_at
            self._hidden_at = None
            if self.store.has_pin and not self.locked and away > LOCK_AFTER:
                self.locked = True
                self.close()
            self.render()
            if away > RESUME_SYNC_AFTER and self.can_auto_sync() and not self.store.is_solo:
                self._diag(f"powrót do aplikacji po {away:.0f} s — synchronizacja")
                self.background_sync(upload_only=False, quiet=True)

    def unlock(self) -> None:
        self.locked = False
        self.render()

    def process_due(self, quiet: bool = True) -> int:
        try:
            count, settled = self.store.process_due()
        except Exception:
            log.exception("Błąd księgowania zaległych płatności")
            return 0
        if count or settled:
            self.render()
            if not quiet:
                parts = [f"Zaksięgowano stałe płatności i raty: {count}."] if count else []
                self.toast(" ".join(parts + settled))
        return count

    def backup_reminder(self) -> bool:
        """Bez komputera: przypomnienie o kopii, gdy nie zapisuje się sama, a dane się zmieniły (≥ 7 dni)."""
        store = self.store
        if not store.is_solo or self.can_auto_sync() or not store.backup_needed:
            return False
        age = store.backup_age_days()
        if age is None:  # jeszcze żadnej kopii — przypominamy, gdy jest już co chronić
            return store.has_transactions() or len(store.accounts()) > 2
        return age >= 7

    def apply_theme(self, name: str, render: bool = True) -> None:
        self.store.set_theme(name)
        self.p = palette(name)
        self.page.theme = flet_theme(self.p)
        self.page.dark_theme = flet_theme(self.p)
        self.page.bgcolor = self.p.bg
        if render:
            self.render()

    # ================================================================ rysowanie

    def render(self) -> None:
        self._scroll_top = False
        notice = self._daily_due() if not self.locked else ""
        try:
            self._render()
        except Exception:  # błąd jednego ekranu nie może zamknąć aplikacji
            log.exception("Błąd rysowania ekranu")
            self.body.controls = [txt("Wystąpił błąd ekranu:\n" + traceback.format_exc(limit=3), 12, self.p.negative,
                                      selectable=True)]
        self.page.update()
        if self._scroll_top:
            self.page.run_task(self._scroll_to_top)
        if self.web:  # przeglądarka: zapis bazy w pamięci przeglądarki po każdej zmianie
            self.page.run_task(self._persist_web)
        if notice:
            self.toast(notice)

    def _daily_due(self) -> str:
        """Bez komputera: raz dziennie (także gdy aplikacja jest otwarta przez noc) księguje zaległe płatności."""
        from datetime import date

        if not self.store.is_solo or self._due_checked == date.today():
            return ""
        self._due_checked = date.today()
        try:
            count, settled = self.store.process_due()
        except Exception:
            log.exception("Błąd księgowania zaległych płatności")
            return ""
        parts = [f"Zaksięgowano stałe płatności i raty: {count}."] if count else []
        return " ".join(parts + settled)

    async def _persist_web(self) -> None:
        from mf_mobile import web_storage

        try:
            await web_storage.save(self.prefs)
        except Exception:
            log.exception("Nie udało się zapisać danych w przeglądarce")
            if not self._storage_warned:  # np. brak miejsca — użytkownik musi wiedzieć
                self._storage_warned = True
                self.toast("Nie udało się zapisać danych w pamięci telefonu. Zrób kopię zapasową "
                           "(ikona chmurki).", error=True)

    async def _scroll_to_top(self) -> None:
        try:
            await self.body.scroll_to(offset=0, duration=0)
        except Exception:
            pass

    def _render(self) -> None:
        from mf_mobile.screens import accounts, dashboard, envelopes, goals, settings, sync_screen, transactions, welcome

        p = self.p
        key = (self.subpage, self.tab, self.store.ym, self.locked)
        if key != self._screen_key:  # nowy ekran (albo miesiąc) => lista od góry; po zmianie danych pozycja zostaje
            self._screen_key = key
            self._scroll_top = True
        if self.full:  # ekran blokady / powitalny bez menu bocznego
            self.root.content = self.body
        if self.locked:
            from mf_mobile.screens import lock

            self.page.appbar = None
            self.page.navigation_bar = None
            self.page.floating_action_button = None
            self.body.controls = lock.build(self)
            return
        if self.subpage == "welcome":
            self.page.appbar = None
            self.page.navigation_bar = None
            self.page.floating_action_button = None
            self.body.controls = welcome.build(self)
            return
        if self.full:
            self._render_full()
            return
        if self.subpage in ("sync", "settings", "recurring", "analysis", "diag"):
            from mf_mobile.screens import analysis, backup_screen, diag_screen, recurring_screen

            solo = self.store.is_solo
            title, builder = {
                "sync": ("Kopia zapasowa", backup_screen.build) if solo else ("Synchronizacja", sync_screen.build),
                "settings": ("Ustawienia", settings.build),
                "diag": ("Diagnostyka", diag_screen.build),
                "recurring": ("Stałe płatności", recurring_screen.build),
                "analysis": ("Analiza", analysis.build),
            }[self.subpage]
            self.page.appbar = self._appbar(title, back=True)
            self.page.navigation_bar = None
            self.page.floating_action_button = None
            self.body.controls = builder(self)
            return
        self.page.appbar = self._appbar(TABS[self.tab][0])
        self.page.navigation_bar = ft.NavigationBar(
            selected_index=self.tab, bgcolor=p.panel, indicator_color=p.accent_deep, on_change=self._on_tab,
            destinations=[ft.NavigationBarDestination(icon=icon, selected_icon=ft.Icon(sel, color=p.accent),
                                                      label=label) for label, icon, sel in TABS])
        self.page.floating_action_button = self._fab()
        builders = [dashboard.build, transactions.build, envelopes.build, accounts.build, goals.build]
        controls: List[ft.Control] = []
        if self.tab in MONTH_TABS:
            controls.append(self._month_switcher())
        controls += builders[self.tab](self)
        self.body.controls = controls

    def _appbar(self, title: str, back: bool = False) -> ft.AppBar:
        p = self.p
        pending = len(self.store.pending())
        if self.store.is_solo:  # bez komputera: kopia zapasowa zamiast synchronizacji
            remind = self.backup_reminder()
            sync_icon = ft.IconButton(
                icon=ft.Icons.BACKUP_OUTLINED, icon_color=p.warning if remind else p.accent, tooltip="Kopia zapasowa",
                badge=ft.Badge(label="!", bgcolor=p.warning, text_color=p.on_accent) if remind else None,
                on_click=lambda e: self.open_subpage("sync"))
        else:
            sync_icon = ft.IconButton(
                icon=ft.Icons.SYNC, icon_color=p.warning if pending else p.accent, tooltip="Synchronizacja",
                badge=ft.Badge(label=str(pending), bgcolor=p.warning, text_color=p.on_accent) if pending else None,
                on_click=lambda e: self.open_subpage("sync"))
        actions: List[ft.Control] = []
        if not back:
            actions = [sync_icon, ft.IconButton(icon=ft.Icons.SETTINGS_OUTLINED, icon_color=p.muted,
                                                tooltip="Ustawienia", on_click=lambda e: self.open_subpage("settings"))]
        title_row = ft.Row([bold("MATRIX", 13, p.accent), bold(title, 18, p.text)], spacing=8) if not back \
            else bold(title, 18, p.text)
        return ft.AppBar(title=title_row, bgcolor=p.bg, actions=actions,
                         leading=ft.IconButton(icon=ft.Icons.ARROW_BACK, icon_color=p.text,
                                               on_click=lambda e: self.close_subpage()) if back else None,
                         automatically_imply_leading=False)

    def _month_switcher(self) -> ft.Row:
        p = self.p
        return ft.Row([
            ft.IconButton(icon=ft.Icons.CHEVRON_LEFT, icon_color=p.accent, on_click=lambda e: self.shift_month(-1)),
            bold(month_label(self.store.ym), 16, p.text, text_align=ft.TextAlign.CENTER, expand=True),
            ft.IconButton(icon=ft.Icons.CHEVRON_RIGHT, icon_color=p.accent, on_click=lambda e: self.shift_month(1)),
        ], alignment=ft.MainAxisAlignment.CENTER)

    def _fab(self) -> Optional[ft.FloatingActionButton]:
        from mf_mobile import forms

        p = self.p
        if self.tab == 3:
            return ft.FloatingActionButton(icon=ft.Icons.SWAP_HORIZ, bgcolor=p.accent, foreground_color=p.on_accent,
                                           tooltip="Przelew", on_click=lambda e: forms.transfer_dialog(self))
        if self.tab == 4:
            if not self.store.can_manage:
                return None
            from mf_mobile import manage

            return ft.FloatingActionButton(icon=ft.Icons.ADD, bgcolor=p.accent, foreground_color=p.on_accent,
                                           tooltip="Nowy cel", on_click=lambda e: manage.goal_sheet(self))
        return ft.FloatingActionButton(icon=ft.Icons.ADD, bgcolor=p.accent, foreground_color=p.on_accent,
                                       tooltip="Nowy wydatek", on_click=lambda e: forms.transaction_sheet(self))

    # ================================================================ nawigacja

    def _on_tab(self, e: Any) -> None:
        self.tab = int(e.control.selected_index)
        self.render()

    def go_tab(self, index: int) -> None:
        if self.full and index == MORE_TAB:  # na Androidzie karta 4 to Cele; w pełnej wersji Cele są w „Więcej”
            self.go_section("goals")
            return
        self.subpage = None
        self.tab = index
        self.render()

    def open_subpage(self, name: str) -> None:
        self._parent = self.subpage if self.subpage not in (None, "welcome", name) else None
        self.subpage = name
        self.render()

    def close_subpage(self) -> None:
        parent, self._parent = self._parent, None
        self.subpage = parent if parent and self.store.has_data else (None if self.store.has_data else "welcome")
        self.render()

    def shift_month(self, delta: int) -> None:
        self.store.shift_month(delta)
        self.render()

    # ================================================================ komunikaty / okna

    def toast(self, message: str, error: bool = False) -> None:
        p = self.p
        self.page.show_dialog(ft.SnackBar(content=txt(message, 14, p.on_accent if not error else "#FFFFFF"),
                                          bgcolor=p.accent if not error else p.negative,
                                          behavior=ft.SnackBarBehavior.FLOATING, duration=3500))

    def show(self, dialog: ft.Control) -> None:
        self.page.show_dialog(dialog)

    def close(self) -> None:
        try:
            self.page.pop_dialog()
        except Exception:
            pass

    def confirm(self, title: str, message: str, on_yes: Callable[[], None], yes: str = "Tak",
                danger: bool = True) -> None:
        p = self.p
        if self.full and yes == "Usuń" and self.store.skip_delete_confirm:  # opcja: usuwanie bez pytania
            self.run_action(on_yes)
            return

        def yes_click(e: Any) -> None:
            self.close()
            self.run_action(on_yes)

        self.show(ft.AlertDialog(
            title=bold(title, 18), content=txt(message, 14, p.text), bgcolor=p.panel,
            actions=[ft.TextButton(content="Anuluj", on_click=lambda e: self.close(),
                                   style=ft.ButtonStyle(color=p.muted)),
                     ft.FilledButton(content=yes, on_click=yes_click,
                                     style=ft.ButtonStyle(bgcolor=p.negative if danger else p.accent,
                                                          color="#000000"))]))

    def run_action(self, action: Callable[[], Any], success: Optional[str] = None) -> bool:
        """Wykonuje zmianę danych; błąd silnika (np. brak środków) pokazuje jako komunikat."""
        try:
            action()
            self.store.touch()
        except ValueError as e:
            self.toast(str(e), error=True)
            return False
        except Exception as e:  # pragma: no cover - nieoczekiwany błąd
            log.exception("Błąd operacji")
            self.toast(f"Błąd: {e}", error=True)
            return False
        if success:
            self.toast(success)
        self.render()
        if self.can_auto_sync():  # zmiana trafia sama do zapamiętanego pliku (np. w OneDrive)
            self.background_sync(upload_only=True, quiet=True)
        return True

    # ================================================================ zapamiętane pliki (Android) w tle

    def _new_saf(self) -> Any:
        """Rozszerzenie „zapamiętane pliki” — tylko w aplikacji na Androida (brak na iPhonie i w testach)."""
        if self.web or getattr(self.page, "platform", None) not in (ft.PagePlatform.ANDROID,
                                                                     ft.PagePlatform.ANDROID_TV):
            return None
        try:
            from flet_saf import Saf
        except ImportError:
            log.warning("Brak rozszerzenia flet-saf — zapamiętane pliki niedostępne")
            return None
        return Saf()

    def can_auto_sync(self) -> bool:
        st = self.store
        return (not self.web and self.files.configured and self.files.auto and not st.is_demo
                and len(st.password or "") >= 6)

    def background_sync(self, upload_only: bool = False, quiet: bool = False, force: bool = False) -> None:
        """Zapis / odczyt zapamiętanych plików w tle (bez blokowania ekranu).

        Po zwykłej zmianie danych (quiet + upload_only) — z opóźnieniem: kilka zmian = jeden zapis."""
        delayed = quiet and upload_only and not force
        if delayed:
            if self._backup_scheduled:
                return
            self._backup_scheduled = True
        self.page.run_task(self._sync_task, upload_only, quiet, force, delayed)

    async def _sync_task(self, upload_only: bool, quiet: bool, force: bool, delayed: bool) -> None:
        from mf_mobile.saved_files import FilesError

        if delayed:
            await asyncio.sleep(BACKUP_DELAY)
            self._backup_scheduled = False
        async with self._sync_lock:
            try:
                report = await self.files.sync(upload_only=upload_only, force=force)
                self.sync_status = report.text().capitalize()
                self._diag(f"wynik: {report.text()}")
                if not quiet or report.downloaded or report.rejected:
                    self.render()
                    if report.rejected:
                        self.toast(f"Komputer odrzucił zmian: {len(report.rejected)} — szczegóły w Synchronizacji.",
                                   error=True)
                    elif not quiet:
                        self.toast(self.sync_status)
            except FilesError as e:  # np. plik przeniesiony — użytkownik musi wskazać go ponownie
                self.sync_status = f"Błąd zapisu: {e}"
                self.render()
                if not quiet or not self._files_warned:
                    self._files_warned = True
                    self.toast(str(e), error=True)
            except Exception as e:  # pragma: no cover - nieoczekiwany błąd
                log.exception("Błąd zapamiętanych plików")
                self._diag(f"nieoczekiwany błąd: {e.__class__.__name__}: {e}")
                self.sync_status = f"Błąd: {e}"
                if not quiet:
                    self.toast(str(e), error=True)


async def main(page: ft.Page) -> None:
    logging.basicConfig(level=logging.INFO)
    from mf_mobile.config import is_web

    prefs = None
    if is_web():  # iPhone / przeglądarka: dane z pamięci przeglądarki
        from mf_mobile import web_storage

        prefs = web_storage.new_prefs()
        await web_storage.restore(prefs)
    app = MobileApp(page)
    app.prefs = prefs
    page.data = app
    app.start()


__all__ = ["MobileApp", "main", "MOBILE_VERSION"]
