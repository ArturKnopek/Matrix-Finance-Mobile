"""Pełna wersja: Pomoc — gdzie jest każda funkcja programu na komputer i jak działa na telefonie."""

from __future__ import annotations

from typing import Any, List, Tuple

import flet as ft

from mf_mobile.ui import IOS_COLORS, bold, card, ios_group, ios_row, txt

TOPICS: List[Tuple[str, Any, str, List[Tuple[str, str]]]] = [
    ("Pulpit", ft.Icons.SPACE_DASHBOARD_OUTLINED, "green", [
        ("Do wydania", "ile zostało z planu w kopertach (plan − wydatki)"),
        ("Bilans", "przychody − wydatki; „odłożono” — przelewy na oszczędności i cele"),
        ("+ (przycisk)", "nowy wydatek lub dochód — sklep, koperta i konto podpowiadają się same"),
    ]),
    ("Transakcje", ft.Icons.RECEIPT_LONG_OUTLINED, "gray", [
        ("Filtry", "koperta, konto, rodzaj (wydatki / dochody / inne) i wyszukiwanie"),
        ("Wszystkie miesiące", "przełącznik pod polem wyszukiwania"),
        ("Edycja / usuwanie", "dotknij wpis; przelewy i operacje na celach usuwasz i dodajesz ponownie"),
    ]),
    ("Koperty", ft.Icons.MAIL_OUTLINE, "purple", [
        ("Plan miesiąca", "budżety wszystkich kopert — tylko w tym miesiącu albo od niego na stałe"),
        ("Odłóż na oszczędności", "wolne środki i reszty z kopert jednym przelewem na konto lub cel"),
        ("Dotknij kopertę", "wydatek z koperty, korekta, przesunięcie środków, edycja, usunięcie"),
        ("Elastyczna", "reszta przechodzi na kolejny miesiąc"),
    ]),
    ("Konta", ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED, "blue", [
        ("Dotknij konto", "przelew, wpłata / wypłata, korekta salda (także bez wpisu w historii), wycena, odsetki, "
                          "wpłata zewnętrzna (PPK), auto-oszczędzanie, edycja, zamknięcie"),
        ("Lokaty i obligacje", "odsetki i zwrot po terminie liczą się same; możesz zerwać przed terminem"),
        ("Kredyty i raty", "raty księgują się same; nadpłata, „ile zostało”, zmiana raty i terminu"),
    ]),
    ("Więcej", ft.Icons.MORE_HORIZ, "orange", [
        ("Cele", "wpłata, wypłata, korekta stanu, plan miesięczny do terminu"),
        ("Automaty", "stałe płatności (rachunki, pensja, przelewy, odkładanie) i reguły automatycznego odkładania"),
        ("Kalendarz", "wydatki każdego dnia, zaplanowane płatności i raty, koniec lokat; + dodaje wpis w dniu"),
        ("Raporty", "bilans, efektywność, trend, TOP koperty i sklepy, filtr konta, druk/PDF, TXT, CSV, archiwum"),
        ("Analiza i doradca", "tempo wydatków, prognoza na koniec miesiąca, wskazówki"),
        ("Szukaj wszędzie", "lupa u góry — transakcje ze wszystkich miesięcy, konta, koperty, cele, płatności"),
    ]),
    ("Ustawienia", ft.Icons.SETTINGS_OUTLINED, "gray", [
        ("Miesiąc roboczy", "strzałki przy miesiącu albo dotknij nazwę miesiąca"),
        ("Stany początkowe", "salda kont i celów bez wpisów w historii — przy zakładaniu aplikacji"),
        ("Dane", "eksport JSON / CSV / kopia .mfx, import CSV, przywracanie z kopii lub JSON z komputera"),
        ("Bezpieczeństwo", "PIN przy starcie; kopia zapasowa szyfrowana hasłem"),
    ]),
]

FORMS = [
    ("Kwota", "12,50 · 1 200 · także działania: 12,5+3*2"),
    ("Data", "Dziś / Wczoraj albo kalendarz"),
    ("Usuwanie", "potwierdzenie można wyłączyć w Ustawieniach › Opcje"),
]

DIFFERENCES = (
    "Na komputerze logujesz się hasłem użytkownika (opcjonalnie szyfrowanie bazy i YubiKey). Na telefonie dane chroni "
    "blokada telefonu, PIN aplikacji i zaszyfrowana kopia zapasowa. Jeden telefon = jedna osoba (bez listy "
    "użytkowników). Wszystko inne działa jak w programie na komputer — także bez komputera.")
SYNC_HELP = (
    "Android: Synchronizacja › wybierz dysk (Dysk Google, OneDrive albo inne miejsce — raz) — potem telefon sam zapisuje zmiany i wczytuje "
    "dane z komputera (po każdej zmianie, przy otwarciu aplikacji, co 2 minuty). iPhone: „Pobierz dane” i „Wyślij "
    "zmiany” ręcznie. Gdy coś nie działa: Ustawienia › Diagnostyka.")


def build(app: Any) -> List[ft.Control]:
    p = app.p
    out: List[ft.Control] = []
    for title, icon, color, items in TOPICS:
        rows = [ios_row(p, icon, name, desc, color=IOS_COLORS[color], chevron=False) for name, desc in items]
        out += ios_group(p, rows, title)
    out += ios_group(p, [ios_row(p, ft.Icons.KEYBOARD_OUTLINED, n, d, color=IOS_COLORS["teal"], chevron=False)
                         for n, d in FORMS], "Formularze")
    device = "iPhone" if getattr(app, "web", False) else "Telefon"
    out.append(card(p, ft.Column([bold(f"{device} a komputer", 15, p.text), txt(DIFFERENCES, 13, p.muted)],
                                 spacing=6)))
    out.append(card(p, ft.Column([bold("Synchronizacja z komputerem", 15, p.text), txt(SYNC_HELP, 13, p.muted)],
                                 spacing=6)))
    out.append(card(p, ft.Column([
        bold("Dane i kopia", 15, p.text),
        txt("Kopia (.mfx) ma ten sam format co eksport na komputerze: program na komputer › Ustawienia › Import "
            "danych › plik i hasło. W drugą stronę: na komputerze Eksport danych, tu Kopia zapasowa › Przywróć "
            "z pliku (.mfx lub .json).", 13, p.muted)], spacing=6)))
    return out
