"""Atrapa rozszerzenia flet-saf (systemowe okno plików Androida + dostawca OneDrive) do testów."""
from __future__ import annotations

ONEDRIVE = "com.microsoft.skydrive.content.StorageAccessProvider"


class FakeSaf:
    def __init__(self) -> None:
        self.files: dict = {}  # uri -> bytes
        self.cancel = False
        self.persist = True
        self.fail = ""  # tekst wyjątku zgłaszanego przy zapisie / odczycie
        self.open_uri = ""  # plik wskazany w oknie „otwórz”
        self.can_write = True  # dostawca pozwala na trwały zapis
        self.released: list = []
        self.writes = 0

    @staticmethod
    def uri_for(name: str) -> str:
        return f"content://{ONEDRIVE}/document/MatrixFinance%2F{name}"

    def put(self, name: str, data: bytes) -> str:
        uri = self.uri_for(name)
        self.files[uri] = data
        return uri

    def _info(self, uri: str) -> dict:
        return {"uri": uri, "name": uri.rsplit("%2F", 1)[-1], "authority": ONEDRIVE, "persisted": self.persist,
                "can_read": True, "can_write": self.can_write}

    async def create_document(self, name: str, mime: str = "application/octet-stream"):
        if self.cancel:
            return None
        uri = self.uri_for(name)
        self.files.setdefault(uri, b"")
        return self._info(uri)

    async def open_document(self, mimes=None, write=False):
        if self.cancel or not self.open_uri:
            return None
        return self._info(self.open_uri)

    async def write(self, uri: str, data: bytes) -> int:
        if self.fail:
            raise RuntimeError(self.fail)
        self.files[uri] = bytes(data)
        self.writes += 1
        return len(data)

    async def read(self, uri: str) -> bytes:
        if self.fail:
            raise RuntimeError(self.fail)
        if uri not in self.files:
            raise RuntimeError("FileNotFoundException: brak pliku")
        return self.files[uri]

    async def info(self, uri: str) -> dict:
        return self._info(uri)

    async def release(self, uri: str) -> None:
        self.released.append(uri)
