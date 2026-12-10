"""
Zapamiętane pliki na Androidzie (Storage Access Framework).

Użytkownik wybiera / tworzy plik RAZ w systemowym oknie (np. w OneDrive), a aplikacja dostaje trwałe
uprawnienie do tego pliku — kolejne zapisy i odczyty działają bez pytania o miejsce, także po ponownym
uruchomieniu telefonu (dopóki plik nie zostanie przeniesiony ani usunięty).
"""

from typing import Any, Dict, List, Optional

import flet as ft

__all__ = ["Saf"]


@ft.control("Saf")
class Saf(ft.Service):
    """Usługa zapamiętanych plików (tylko Android)."""

    async def create_document(self, name: str, mime: str = "application/octet-stream",
                              initial_uri: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Okno „Zapisz jako”: użytkownik wybiera folder (np. Dysk Google › MatrixFinance). None = anulowano.
        initial_uri: okno startuje w folderze tego pliku (Android 8+, jeśli dostawca to obsługuje)."""
        return await self._invoke_method("create", {"name": name, "mime": mime, "initial": initial_uri})

    async def open_document(self, mimes: Optional[List[str]] = None, write: bool = False,
                            initial_uri: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Okno wyboru istniejącego pliku. None = anulowano."""
        return await self._invoke_method("open", {"mimes": mimes or [], "write": write, "initial": initial_uri})

    async def write(self, uri: str, data: bytes) -> Any:
        """Nadpisuje zapamiętany plik (bez pytania). Zwraca opis zapisu: {size, mode, truncated, tried}
        (starsze wersje rozszerzenia: liczbę bajtów)."""
        return await self._invoke_method("write", {"uri": uri, "data": data})

    async def read(self, uri: str) -> bytes:
        return await self._invoke_method("read", {"uri": uri})

    async def info(self, uri: str) -> Dict[str, Any]:
        """Nazwa, rozmiar, data zmiany i stan uprawnień (can_read / can_write)."""
        return await self._invoke_method("info", {"uri": uri})

    async def release(self, uri: str) -> None:
        await self._invoke_method("release", {"uri": uri})
