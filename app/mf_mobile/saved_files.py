"""
Zapamiętane pliki (Android): miejsce w OneDrive wybierasz RAZ, potem aplikacja sama nadpisuje pliki.

Działa przez systemowe okno plików (Storage Access Framework) i rozszerzenie flet-saf: po wybraniu
pliku aplikacja dostaje trwałe uprawnienie do niego — kolejne zapisy i odczyty idą bez pytania,
także po ponownym uruchomieniu telefonu. Nie wymaga logowania do Microsoft ani rejestracji w Azure:
zapisuje aplikacja OneDrive zainstalowana na telefonie.

Pliki:
  * bez komputera  — „backup”:   MatrixFinance-kopia.mfx (kopia zapasowa, nadpisywana po zmianach),
  * z komputerem   — „ops”:      telefon-XXXXXX.mfops   (zmiany z telefonu, nadpisywany po zmianach),
                   — „snapshot”: MatrixFinance.mfsync   (dane z komputera, odczytywane przy starcie).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any, Dict, List

from src.finance import sync

BACKUP, OPS, SNAPSHOT = "backup", "ops", "snapshot"
ROLES = (BACKUP, OPS, SNAPSHOT)
SET_AUTO = "local_files_auto"
SET_LAST = "local_files_last"
SET_SNAPSHOT_DIGEST = "local_files_snapshot_digest"
PROVIDERS = {
    "com.android.externalstorage.documents": "Pamięć telefonu",
    "com.android.providers.downloads.documents": "Pobrane",
    "com.google.android.apps.docs.storage": "Dysk Google",
    "com.dropbox.android.document": "Dropbox",
}


def provider_label(authority: str) -> str:
    a = (authority or "").lower()
    if "skydrive" in a or "onedrive" in a or "microsoft" in a:
        return "OneDrive"
    return PROVIDERS.get(authority or "", authority or "")


class FilesError(Exception):
    """Błąd zapisu / odczytu zapamiętanego pliku (komunikat dla użytkownika)."""


@dataclass
class FilesReport:
    backup: str = ""  # "saved" | "unchanged"
    uploaded: int = 0
    downloaded: bool = False
    confirmed: int = 0
    rejected: List[str] = field(default_factory=list)
    snapshot_at: str = ""

    def text(self) -> str:
        if self.backup:
            return "kopia zapisana" if self.backup == "saved" else "kopia aktualna"
        parts = []
        if self.uploaded:
            parts.append(f"zapisano zmian: {self.uploaded}")
        if self.downloaded:
            parts.append(f"wczytano dane z {sync.format_stamp(self.snapshot_at)}")
            if self.confirmed:
                parts.append(f"potwierdzone przez komputer: {self.confirmed}")
        return "; ".join(parts) or "bez zmian"


class SavedFiles:
    def __init__(self, store: Any, saf: Any = None) -> None:
        self.store = store
        self.saf = saf  # flet_saf.Saf (Android) albo atrapa w testach; None = niedostępne (iPhone, komputer)

    # ------------------------------------------------------------------ stan

    @property
    def available(self) -> bool:
        return self.saf is not None

    def _key(self, role: str, what: str) -> str:
        return f"local_files_{role}_{what}"

    def uri(self, role: str) -> str:
        return self.store.setting(self._key(role, "uri"))

    def remembered(self, role: str) -> bool:
        return bool(self.uri(role))

    def name(self, role: str) -> str:
        return self.store.setting(self._key(role, "name"))

    def label(self, role: str) -> str:
        """Np. „OneDrive › MatrixFinance-kopia.mfx”."""
        if not self.remembered(role):
            return ""
        place = provider_label(self.store.setting(self._key(role, "authority")))
        return f"{place} › {self.name(role)}" if place else self.name(role)

    def last_ok(self, role: str) -> str:
        return self.store.setting(self._key(role, "ok"))

    def error(self, role: str) -> str:
        return self.store.setting(self._key(role, "error"))

    def persisted(self, role: str) -> bool:
        return self.store.setting(self._key(role, "persisted")) != "0"

    @property
    def auto(self) -> bool:
        return self.store.setting(SET_AUTO, "1") == "1"

    def set_auto(self, enabled: bool) -> None:
        self.store.set_setting(SET_AUTO, "1" if enabled else "0")

    def roles_for_mode(self) -> List[str]:
        return [BACKUP] if self.store.is_solo else [SNAPSHOT, OPS]

    @property
    def configured(self) -> bool:
        """Czy jest choć jeden zapamiętany plik dla obecnego trybu pracy."""
        return self.available and any(self.remembered(r) for r in self.roles_for_mode())

    # ------------------------------------------------------------------ wybór (raz)

    def expected_name(self, role: str) -> str:
        from mf_mobile.store import BACKUP_NAME

        return {BACKUP: BACKUP_NAME, OPS: sync.ops_file_name(), SNAPSHOT: sync.SNAPSHOT_FILE}[role]

    def warning(self, role: str) -> str:
        return self.store.setting(self._key(role, "warning"))

    async def choose(self, role: str, existing: bool = True) -> bool:
        """Systemowe okno wyboru pliku.

        existing=True (domyślnie): wskazanie ISTNIEJĄCEGO pliku — działa z OneDrive (OneDrive nie pojawia się
        w oknie „Zapisz jako”, ale pojawia się w oknie „Otwórz”); kopia i plik zmian dostają uprawnienie zapisu.
        existing=False: nowy plik w oknie „Zapisz jako” (pamięć telefonu, Dysk Google…)."""
        if not self.available:
            raise FilesError("Zapamiętane pliki działają w aplikacji na Androida.")
        writable = role != SNAPSHOT
        if role == SNAPSHOT or existing:
            info = await self.saf.open_document([], write=writable)
        else:
            info = await self.saf.create_document(self.expected_name(role), "application/octet-stream")
        if not info:
            return False  # anulowano
        name = info.get("name") or ""
        suffix = {BACKUP: ".mfx", OPS: ".mfops", SNAPSHOT: ".mfsync"}[role]
        if name and not name.lower().endswith(suffix):
            await self._release(info.get("uri"))
            what = {BACKUP: "kopii (MatrixFinance-kopia.mfx)", OPS: f"zmian telefonu ({sync.ops_file_name()})",
                    SNAPSHOT: f"danych z komputera ({sync.SNAPSHOT_FILE})"}[role]
            raise FilesError(f"Wybrano „{name}” — to nie jest plik {what}. Nic nie zapamiętano.")
        if writable and existing and info.get("can_write") is False:
            await self._release(info.get("uri"))
            raise FilesError("Ten plik nie pozwala na zapis z innej aplikacji. W aplikacji OneDrive ustaw folder "
                             "MatrixFinance „Zawsze zachowuj na tym urządzeniu” i wskaż plik ponownie.")
        old = self.uri(role)
        if old and old != info.get("uri"):
            await self._release(old)
        st = self.store
        st.set_setting(self._key(role, "uri"), info.get("uri") or "")
        st.set_setting(self._key(role, "name"), name or self.expected_name(role))
        st.set_setting(self._key(role, "authority"), info.get("authority") or "")
        st.set_setting(self._key(role, "persisted"), "1" if info.get("persisted", True) else "0")
        st.set_setting(self._key(role, "error"), "")
        st.set_setting(self._key(role, "ok"), "")
        warn = ""
        if role == OPS and name and name != sync.ops_file_name():
            warn = (f"Nazwa różni się od {sync.ops_file_name()} — komputer po przetworzeniu przeniesie ten plik "
                    "do „przetworzone” i trzeba będzie wskazać go ponownie. Lepiej wskaż plik o dokładnie tej nazwie.")
        st.set_setting(self._key(role, "warning"), warn)
        if role == SNAPSHOT:
            st.set_setting(SET_SNAPSHOT_DIGEST, "")
        return True

    async def _release(self, uri: Any) -> None:
        if not uri:
            return
        try:
            await self.saf.release(uri)
        except Exception:
            pass

    def forget(self, role: str) -> None:
        for what in ("uri", "name", "authority", "persisted", "error", "ok", "warning"):
            self.store.set_setting(self._key(role, what), "")

    # ------------------------------------------------------------------ zapis / odczyt bez pytania

    async def write(self, role: str, data: bytes) -> None:
        try:
            await self.saf.write(self.uri(role), data)
        except Exception as e:
            self._fail(role, e)
        self.store.set_setting(self._key(role, "ok"), sync.now_iso())
        self.store.set_setting(self._key(role, "error"), "")

    async def read(self, role: str) -> bytes:
        try:
            data = await self.saf.read(self.uri(role))
        except Exception as e:
            self._fail(role, e)
        self.store.set_setting(self._key(role, "ok"), sync.now_iso())
        self.store.set_setting(self._key(role, "error"), "")
        return bytes(data or b"")

    def _fail(self, role: str, e: Exception) -> None:
        text = str(e)
        if "Security" in text or "Permission" in text or "FileNotFound" in text or "not found" in text.lower():
            hint = "brak dostępu do pliku (przeniesiony, usunięty albo uprawnienie wygasło) — wybierz go ponownie"
        else:
            hint = text or e.__class__.__name__
        self.store.set_setting(self._key(role, "error"), hint)
        raise FilesError(f"{self.label(role) or 'Plik'}: {hint}") from e

    # ------------------------------------------------------------------ synchronizacja

    async def sync(self, upload_only: bool = False, force: bool = False) -> FilesReport:
        """Bez komputera: nadpisuje kopię (gdy dane się zmieniły). Z komputerem: zapisuje plik zmian
        i wczytuje dane z komputera (gdy plik się zmienił)."""
        store = self.store
        report = FilesReport()
        if not self.available or store.is_demo:
            return report
        if store.is_solo:
            report.backup = "unchanged"
            if self.remembered(BACKUP) and (force or store.backup_needed):
                await self.write(BACKUP, store.backup_bytes())
                store.mark_backup()
                report.backup = "saved"
        else:
            if not store.password:
                raise FilesError("Ustaw hasło synchronizacji (to samo co na komputerze).")
            pending = store.pending()
            if self.remembered(OPS) and (pending or force):  # force: zapis próbny zaraz po wskazaniu pliku
                _, data = store.ops_file()
                await self.write(OPS, data)
                if pending:
                    store.mark_sent()
                report.uploaded = len(pending)
            if not upload_only and self.remembered(SNAPSHOT):
                raw = await self.read(SNAPSHOT)
                digest = hashlib.sha256(raw).hexdigest()
                if raw and (force or digest != store.setting(SET_SNAPSHOT_DIGEST)):
                    result = store.import_snapshot(raw)
                    store.set_setting(SET_SNAPSHOT_DIGEST, digest)
                    report.downloaded = True
                    report.confirmed = result.confirmed
                    report.rejected = list(result.rejected) + list(result.failed)
                    report.snapshot_at = result.created_at
        store.set_setting(SET_LAST, sync.now_iso())
        return report

    async def restore_bytes(self) -> bytes:
        """Bez komputera: zawartość zapamiętanej kopii (do przywrócenia)."""
        return await self.read(BACKUP)

    async def check(self) -> List[str]:
        """Diagnostyka: co widzi telefon w zapamiętanych plikach (data zmiany, rozmiar, odczyt / zapis)."""
        from datetime import datetime

        out: List[str] = []
        for role in self.roles_for_mode():
            title = {BACKUP: "Kopia", OPS: "Plik zmian telefonu", SNAPSHOT: "Dane z komputera"}[role]
            if not self.remembered(role):
                out.append(f"{title}: nie wskazano pliku.")
                continue
            try:
                info = await self.saf.info(self.uri(role))
            except Exception as e:
                out.append(f"{title} ({self.label(role)}): brak dostępu — {e}. Wskaż plik ponownie.")
                continue
            parts = [f"{title}: {self.label(role)}"]
            if info.get("modified"):
                stamp = datetime.fromtimestamp(int(info["modified"]) / 1000).strftime("%d.%m.%Y %H:%M")
                parts.append(f"zmieniony w chmurze {stamp}")
            if info.get("size") is not None:
                parts.append(f"{int(info['size']) / 1024:.1f} KB")
            rights = "odczyt ✓" if info.get("can_read", True) else "odczyt ✗"
            if role != SNAPSHOT:
                rights += ", zapis ✓" if info.get("can_write", True) else ", zapis ✗ (ustaw folder offline w OneDrive)"
            parts.append(rights)
            out.append(" · ".join(parts))
        if not self.store.is_solo:
            pending = len(self.store.pending())
            out.append(f"Zmiany czekające na potwierdzenie komputera: {pending}."
                       + (" Komputer potwierdza je w nowym pliku MatrixFinance.mfsync (program 2.3.1+, folder "
                          "OneDrive zsynchronizowany na komputerze)." if pending else ""))
            if self.store.snapshot_at:
                out.append(f"Wczytane dane z komputera z: {sync.format_stamp(self.store.snapshot_at)}.")
        return out

    def summary(self) -> Dict[str, str]:
        return {r: self.label(r) for r in ROLES if self.remembered(r)}
