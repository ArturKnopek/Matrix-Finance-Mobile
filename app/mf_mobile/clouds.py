"""
Dyski do synchronizacji z komputerem i do kopii zapasowej: Dysk Google, OneDrive albo inne miejsce
(Dropbox, pamięć telefonu, karta SD…).

Na Androidzie wszystko idzie przez systemowe okno plików — dyski różnią się tylko tym:
  * gdzie w oknie szukać folderu (menu › Dysk Google / OneDrive / …),
  * czy w oknie „Zapisz” da się utworzyć nowy plik. OneDrive tego nie pozwala (nie ma go w oknie „Zapisz”),
    więc plik tworzy się przez „Udostępnij › OneDrive”, a potem wskazuje się go raz w oknie „Otwórz”.
Kroki dopasowują się do dysku, na którym NAPRAWDĘ leży wskazany plik (nie tylko do wybranego przycisku).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Optional

import flet as ft

from mf_mobile.ui import bold, secondary_button, txt

GDRIVE, ONEDRIVE, OTHER = "gdrive", "onedrive", "other"
SET_CLOUD = "local_cloud"


@dataclass(frozen=True)
class Cloud:
    key: str
    name: str
    icon: Any
    where: str  # droga w systemowym oknie plików do folderu
    tip: str = ""
    can_create: bool = True  # czy w oknie „Zapisz” można utworzyć nowy plik na tym dysku
    pc: str = ""  # co ustawić na komputerze


CLOUDS = {
    GDRIVE: Cloud(GDRIVE, "Dysk Google", ft.Icons.ADD_TO_DRIVE,
                  "menu (trzy kreski) › Dysk Google › folder MatrixFinance",
                  pc="„Dysk Google na komputer”, folder np. G:\\Mój dysk\\MatrixFinance"),
    ONEDRIVE: Cloud(ONEDRIVE, "OneDrive", ft.Icons.CLOUD_OUTLINED,
                    "menu (trzy kreski) › OneDrive › folder MatrixFinance",
                    tip="Aplikacja OneDrive musi być zainstalowana i zalogowana na to samo konto co komputer. Nowa "
                        "aplikacja OneDrive daje innym aplikacjom pliki tylko do odczytu — wtedy dane z komputera "
                        "wczytują się same, a zmiany z telefonu wysyłasz przyciskiem „Wyślij zmiany”.",
                    can_create=False, pc="OneDrive, folder np. C:\\Users\\…\\OneDrive\\MatrixFinance"),
    OTHER: Cloud(OTHER, "Inne miejsce", ft.Icons.FOLDER_OUTLINED,
                 "menu (trzy kreski) › wybierz miejsce (Dropbox, pamięć telefonu, karta SD…) › folder MatrixFinance",
                 pc="folder tego samego dysku na komputerze (np. Dropbox)"),
}
ORDER = (GDRIVE, ONEDRIVE, OTHER)
SUBTITLES = {GDRIVE: "", ONEDRIVE: "", OTHER: "Dropbox, pamięć telefonu, karta SD…"}


def kind_of(authority: str) -> str:
    """Dysk po dostawcy pliku z okna systemowego."""
    a = (authority or "").lower()
    if "skydrive" in a or "onedrive" in a or "microsoft" in a:
        return ONEDRIVE
    if a.startswith("com.google.android.apps.docs"):
        return GDRIVE
    return OTHER


def chosen(store: Any) -> str:
    value = store.setting(SET_CLOUD)
    return value if value in CLOUDS else GDRIVE


def set_chosen(store: Any, key: str) -> None:
    store.set_setting(SET_CLOUD, key if key in CLOUDS else GDRIVE)


def buttons(app: Any, on_pick: Callable[[str], Any]) -> ft.Control:
    """Przyciski wyboru dysku: Dysk Google · OneDrive · Inne miejsce."""
    p = app.p
    rows = []
    for key in ORDER:
        c = CLOUDS[key]
        label = f"{c.name} ({SUBTITLES[key]})" if SUBTITLES[key] else c.name
        rows.append(secondary_button(p, label, lambda e, k=key: on_pick(k), c.icon))
    return ft.Column(rows, spacing=8, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)


def choice_dialog(app: Any, title: str, on_pick: Callable[[str], Any], note: Optional[str] = None) -> None:
    """Okno „wybierz dysk” (np. przy zmianie miejsca)."""
    p = app.p

    def pick(key: str) -> None:
        app.close()
        on_pick(key)

    content = [txt(note, 13, p.muted)] if note else []
    content.append(buttons(app, pick))
    app.show(ft.AlertDialog(
        bgcolor=p.panel, title=bold(title, 17),
        content=ft.Column(content, tight=True, spacing=10, scroll=ft.ScrollMode.AUTO),
        actions=[ft.TextButton(content="Anuluj", on_click=lambda e: app.close(), style=ft.ButtonStyle(color=p.muted))]))
