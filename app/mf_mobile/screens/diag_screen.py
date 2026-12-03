"""Diagnostyka (Ustawienia › Diagnostyka): dziennik synchronizacji, test plików, raport do skopiowania / wysłania."""

from __future__ import annotations

from typing import Any, List

import flet as ft

from mf_mobile import diag
from mf_mobile.ui import bold, card, primary_button, secondary_button, txt

SHOWN_LINES = 150  # na ekranie ostatnie wpisy; w raporcie (kopiuj / udostępnij) cały dziennik


def build(app: Any) -> List[ft.Control]:
    p, store, files = app.p, app.store, app.files
    out: List[ft.Control] = [card(p, ft.Column([
        bold("Gdy synchronizacja nie działa", 15, p.text),
        txt("1. Dotknij „Test plików teraz” (zapis próbny i odczyt kontrolny).  2. Na komputerze zrób zmianę i "
            "poczekaj 2–3 minuty.  3. „Udostępnij raport” albo „Kopiuj raport” i wyślij go — widać w nim każdy krok: "
            "kiedy telefon zapisywał i czytał pliki, ich rozmiar i datę zmiany w chmurze oraz pełny tekst błędów. "
            "Raport nie zawiera haseł ani kwot.", 13, p.muted),
    ], spacing=6))]

    async def run_test(e: Any) -> None:
        app.toast("Sprawdzam pliki…")
        try:
            lines = await files.self_test()
        except Exception as err:  # pragma: no cover - zabezpieczenie
            lines = [f"Błąd testu: {err}"]
        app.render()
        app.show(ft.AlertDialog(
            bgcolor=p.panel, title=bold("Wynik testu plików", 17),
            content=ft.Column([txt(x, 13, p.text, selectable=True) for x in lines], tight=True, spacing=6,
                              scroll=ft.ScrollMode.AUTO),
            actions=[ft.TextButton(content="OK", on_click=lambda ev: app.close())]))

    async def copy(e: Any) -> None:
        try:
            await app.clipboard.set(diag.report(app))
            app.toast("Skopiowano raport — wklej go w wiadomości.")
        except Exception as err:
            app.toast(f"Nie udało się skopiować: {err}", error=True)

    async def share(e: Any) -> None:
        try:
            await app.share.share_text(diag.report(app), title="Raport diagnostyczny Matrix Finance",
                                       subject="Matrix Finance — diagnostyka synchronizacji")
        except Exception as err:
            app.toast(f"Nie udało się otworzyć „Udostępnij”: {err}", error=True)

    def clear(e: Any) -> None:
        diag.clear(store)
        diag.log(store, "dziennik wyczyszczony")
        app.render()

    if files.available and files.configured:
        out.append(primary_button(p, "Test plików teraz", run_test, ft.Icons.FACT_CHECK_OUTLINED))
    out.append(ft.Row([secondary_button(p, "Kopiuj raport", copy, ft.Icons.COPY),
                       secondary_button(p, "Udostępnij raport", share, ft.Icons.SHARE)], spacing=8))
    report = diag.report(app).split("\n")
    head_end = report.index("Dziennik (od najstarszych):") if "Dziennik (od najstarszych):" in report else len(report)
    out.append(card(p, ft.Column([txt(x, 12, p.text, selectable=True) for x in report[:head_end] if x], spacing=3)))
    entries = diag.entries(store)
    out.append(ft.Row([bold(f"Dziennik — ostatnie {min(len(entries), SHOWN_LINES)} z {len(entries)}", 13, p.muted,
                            expand=True),
                       ft.TextButton(content="Wyczyść", on_click=clear, style=ft.ButtonStyle(color=p.muted))]))
    shown = list(reversed(entries[-SHOWN_LINES:]))  # najnowsze na górze
    out.append(card(p, ft.Column([txt(x, 11, p.negative if "BŁĄD" in x or "błąd" in x else p.text, selectable=True)
                                  for x in shown] or [txt("Pusty — pojawi się po pierwszej synchronizacji.", 12,
                                                          p.muted)], spacing=4)))
    return out
