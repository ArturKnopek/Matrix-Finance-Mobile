"""Atrapa rozszerzenia flet-saf (systemowe okno plików Androida + dostawca OneDrive) do testów."""
from __future__ import annotations

ONEDRIVE = "com.microsoft.skydrive.content.StorageAccessProvider"
GDRIVE = "com.google.android.apps.docs.storage"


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
        self.authority = ONEDRIVE
        self.initial_uri = None
        self.created: list = []
        self.truncate = True  # False: zapis krótszych danych zostawia końcówkę starej treści (jak OneDrive)
        self.modified: dict = {}  # uri -> czas zmiany (ms) podawany przez dostawcę
        self.write_result = None  # opis zapisu jak z rozszerzenia (słownik) zamiast liczby bajtów
        self.fail_write_for = ""  # fragment adresu, dla którego zapis się nie udaje (np. plik zmian)
        self.fail_write_text = ("PlatformException(write_failed, IOException: Nie udało się zapisać pliku (wt: dostawca "
                                "dał plik TYLKO DO ODCZYTU (plik, 308 B, tylko odczyt)))")

    @staticmethod
    def uri_for(name: str) -> str:
        return f"content://{ONEDRIVE}/document/MatrixFinance%2F{name}"

    def put(self, name: str, data: bytes) -> str:
        uri = self.uri_for(name)
        self.files[uri] = data
        return uri

    def _info(self, uri: str) -> dict:
        out = {"uri": uri, "name": uri.rsplit("%2F", 1)[-1], "authority": self.authority, "persisted": self.persist,
               "can_read": True, "can_write": self.can_write}
        if uri in self.modified:
            out["modified"] = self.modified[uri]
        return out

    async def create_document(self, name: str, mime: str = "application/octet-stream", initial_uri=None):
        self.initial_uri = initial_uri
        if self.cancel:
            return None
        uri = self.uri_for(name)
        self.files.setdefault(uri, b"")
        self.created.append(name)
        return self._info(uri)

    async def open_document(self, mimes=None, write=False, initial_uri=None):
        if self.cancel or not self.open_uri:
            return None
        return self._info(self.open_uri)

    async def write(self, uri: str, data: bytes):
        if self.fail:
            raise RuntimeError(self.fail)
        if self.fail_write_for and self.fail_write_for in uri:
            raise RuntimeError(self.fail_write_text)
        old = self.files.get(uri, b"")
        data = bytes(data)
        self.files[uri] = data if self.truncate else data + old[len(data):]
        self.writes += 1
        if self.write_result is not None:
            return self.write_result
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
