"""
Diagnostyka synchronizacji (Ustawienia › Diagnostyka): dziennik kroków zapisu i odczytu plików.

Każdy krok trafia do dziennika (ostatnie 400 wpisów, tylko na tym urządzeniu — klucz „local_…” nie jest
eksportowany ani wysyłany): kiedy i dlaczego ruszyła synchronizacja, który plik (dostawca, nazwa, rozmiar, data zmiany
w chmurze, uprawnienia), ile bajtów zapisano / odczytano, czy dane z komputera się zmieniły, co potwierdził komputer
i pełny tekst każdego błędu. Raport (wersje, tryb, pliki + dziennik) można skopiować albo udostępnić, żeby łatwo
ustalić, gdzie jest problem. Bez haseł i bez treści finansowych.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, List

SET_LOG = "local_diag_log"
MAX_LINES = 400


def log(store: Any, text: str) -> None:
    """Dopisuje wpis do dziennika (nigdy nie zgłasza błędu — diagnostyka nie może zepsuć synchronizacji)."""
    try:
        lines = entries(store)
        lines.append(f"{datetime.now():%d.%m %H:%M:%S}  {text}")
        store.set_setting(SET_LOG, json.dumps(lines[-MAX_LINES:], ensure_ascii=False))
    except Exception:  # pragma: no cover - np. baza zamknięta w trakcie
        pass


def entries(store: Any) -> List[str]:
    try:
        data = json.loads(store.setting(SET_LOG) or "[]")
        return [str(x) for x in data] if isinstance(data, list) else []
    except (ValueError, TypeError):
        return []


def clear(store: Any) -> None:
    store.set_setting(SET_LOG, "[]")


def short_uri(uri: str) -> str:
    """Adres pliku bez zbędnej długości (dostawca + koniec identyfikatora)."""
    if not uri:
        return "—"
    if len(uri) <= 90:
        return uri
    return uri[:55] + "…" + uri[-30:]


def file_info_text(info: Any) -> str:
    """Opis pliku z okna systemowego / zapytania o plik (nazwa, rozmiar, data zmiany, uprawnienia)."""
    if not isinstance(info, dict):
        return str(info)
    parts = [str(info.get("name") or "?")]
    if info.get("size") is not None:
        parts.append(f"{int(info['size'])} B")
    if info.get("modified"):
        try:
            parts.append("zmieniony " + datetime.fromtimestamp(int(info["modified"]) / 1000).strftime("%d.%m %H:%M:%S"))
        except (TypeError, ValueError, OSError):
            pass
    parts.append(f"odczyt={'tak' if info.get('can_read', True) else 'NIE'}")
    parts.append(f"zapis={'tak' if info.get('can_write', True) else 'NIE'}")
    if "supports_write" in info:
        parts.append(f"dostawca-zapis={'tak' if info['supports_write'] else 'NIE'}")
    if "persisted" in info:
        parts.append(f"trwałe={'tak' if info['persisted'] else 'NIE'}")
    if info.get("query_error"):
        parts.append(f"błąd-zapytania={info['query_error']}")
    parts.append(f"dostawca={info.get('authority') or '?'}")
    return " · ".join(parts)


def report(app: Any) -> str:
    """Pełny raport diagnostyczny do skopiowania / wysłania."""
    from mf_mobile import MOBILE_VERSION
    from mf_mobile.saved_files import OPS, ROLES, SNAPSHOT
    from src.finance import sync
    from src.version import APP_VERSION

    store, files = app.store, app.files
    platform = "iPhone / przeglądarka" if getattr(app, "web", False) else str(getattr(app.page, "platform", "?"))
    mode = "dane przykładowe" if store.is_demo else ("bez komputera" if store.is_solo else "z komputerem")
    pending = store.pending() if not store.is_solo else []
    lines = [
        f"Matrix Finance Mobile {MOBILE_VERSION} · silnik {APP_VERSION} · {platform}",
        f"Raport z: {datetime.now():%d.%m.%Y %H:%M:%S}",
        f"Tryb pracy: {mode} · pełna wersja: {'tak' if getattr(app, 'full', False) else 'nie'}",
        f"Zapamiętane pliki (Android): {'dostępne' if files.available else 'niedostępne'} · automatycznie: "
        f"{'tak' if files.auto else 'nie'}",
    ]
    if not store.is_solo:
        lines += [
            f"Urządzenie: {sync.device_id()[:6]} · plik zmian telefonu: {sync.ops_file_name()}",
            f"Hasło synchronizacji: {'ustawione' if len(store.password or '') >= 6 else 'BRAK / za krótkie'}",
            f"Dane z komputera z: {sync.format_stamp(store.snapshot_at) if store.snapshot_at else 'jeszcze nie wczytano'}",
            f"Zmiany czekające na potwierdzenie komputera: {len(pending)}"
            + (f" (ostatni zapis pliku zmian: {sync.format_stamp(store.setting('local_ops_sent_at'))})"
               if pending and store.setting("local_ops_sent_at") else ""),
        ]
    last = store.setting("local_files_last")
    lines.append(f"Ostatnia synchronizacja plików: {sync.format_stamp(last) if last else '—'}")
    if getattr(app, "sync_status", ""):
        lines.append(f"Ostatni komunikat: {app.sync_status}")
    for role in ROLES:
        if not files.remembered(role):
            continue
        title = {SNAPSHOT: "Dane z komputera", OPS: "Plik zmian"}.get(role, "Kopia")
        lines.append(f"{title}: {files.label(role)} · trwałe={'tak' if files.persisted(role) else 'NIE'} · "
                     f"ostatnio OK: {sync.format_stamp(files.last_ok(role)) if files.last_ok(role) else '—'}"
                     + (f" · plik zmieniony (wg dostawcy): {files.cloud_modified(role)}"
                        if files.cloud_modified(role) else "")
                     + (f" · BŁĄD: {files.error(role)}" if files.error(role) else ""))
        lines.append(f"   adres: {short_uri(files.uri(role))}")
    lines.append("")
    lines.append("Dziennik (od najstarszych):")
    lines += entries(store) or ["(pusty)"]
    return "\n".join(lines)
