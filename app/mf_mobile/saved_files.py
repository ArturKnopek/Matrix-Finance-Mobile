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
import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from mf_mobile import diag
from src.finance import sync

BACKUP, OPS, SNAPSHOT = "backup", "ops", "snapshot"
ROLES = (BACKUP, OPS, SNAPSHOT)
SET_AUTO = "local_files_auto"
SET_LAST = "local_files_last"
SET_SNAPSHOT_DIGEST = "local_files_snapshot_digest"
SET_SEND = "local_files_send"  # "share": zmiany z telefonu wysyłane przez Udostępnij (dysk tylko do odczytu)
# Dostawcy, którzy dają innym aplikacjom pliki tylko do odczytu: nowy dostawca aplikacji OneDrive (pliki z pamięci
# podręcznej „streamcache”, każdy tryb zapisu → plik tylko do odczytu). Stary dostawca OneDrive
# (com.microsoft.skydrive.content.StorageAccessProvider) pozwalał na zapis.
READ_ONLY_PROVIDERS = ("com.microsoft.skydrive.documents",)


def read_only_provider(authority: str) -> bool:
    return (authority or "") in READ_ONLY_PROVIDERS


def send_file_name() -> str:
    """Nazwa pliku zmian wysyłanego przez Udostępnij: jednorazowa (komputer po dopisaniu przenosi go do
    „przetworzone”), więc kolejne wysyłki nie kolidują z plikiem o tej samej nazwie w chmurze."""
    from datetime import datetime

    return f"telefon-{sync.device_id()[:6]}-{datetime.now().strftime('%Y%m%d-%H%M%S')}{sync.OPS_SUFFIX}"
# stały plik zmian telefonu; „ (1)” dopisuje okno „Zapisz”, gdy plik o tej nazwie już jest (program 2.3.9+ go przyjmie)
LIVE_OPS = re.compile(r"^telefon-[0-9a-f]{6}( \(\d+\))?\.mfops$")
PROVIDERS = {
    "com.android.externalstorage.documents": "Pamięć telefonu",
    "com.android.providers.downloads.documents": "Pobrane",
    "com.google.android.apps.docs.storage": "Dysk Google",
    "com.dropbox.android.document": "Dropbox",
}


def _write_note(result: Any) -> str:
    """Opis zapisu z rozszerzenia (tryb otwarcia, obcięcie, nieudane próby) do dziennika diagnostyki."""
    if not isinstance(result, dict):
        return ""
    out = f", tryb {result.get('mode')}" if result.get("mode") else ""
    if result.get("fd"):
        out += f" [{result['fd']}]"
    if result.get("truncated"):
        out += ", obcięto starą końcówkę"
    if result.get("tried"):
        out += f", wcześniejsze próby: {result['tried']}"
    return out


def stamp_ms(ms: Any) -> str:
    """Czas z dostawcy plików (milisekundy) jako „dd.mm HH:MM:SS”; pusty, gdy brak."""
    from datetime import datetime

    try:
        return datetime.fromtimestamp(int(ms) / 1000).strftime("%d.%m %H:%M:%S") if ms else ""
    except (TypeError, ValueError, OSError):
        return ""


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
    share: int = 0  # zmiany czekające na „Wyślij zmiany” (Udostępnij)

    def text(self) -> str:
        if self.backup:
            return "kopia zapisana" if self.backup == "saved" else "kopia aktualna"
        parts = []
        if self.uploaded:
            parts.append(f"zapisano zmian: {self.uploaded}")
        if self.share:
            parts.append(f"do wysłania przyciskiem „Wyślij zmiany”: {self.share}")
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

    @property
    def connected(self) -> bool:
        """Z komputerem: dane z komputera wskazane, a zmiany telefonu idą do pliku zmian albo przez Udostępnij."""
        return self.available and self.remembered(SNAPSHOT) and (self.remembered(OPS) or self.share_mode)

    @property
    def share_mode(self) -> bool:
        """Zmiany z telefonu wysyłane przyciskiem „Wyślij zmiany” (Udostępnij), bo dysk nie pozwala na zapis."""
        return self.store.setting(SET_SEND) == "share"

    def set_share_mode(self, enabled: bool) -> None:
        self.store.set_setting(SET_SEND, "share" if enabled else "")

    def place(self) -> str:
        """Miejsce synchronizacji, np. „Dysk Google” (dostawca pliku z danymi komputera)."""
        role = SNAPSHOT if self.remembered(SNAPSHOT) else (OPS if self.remembered(OPS) else BACKUP)
        return provider_label(self.store.setting(self._key(role, "authority")))

    async def usable(self, role: str) -> bool:
        """Czy zapamiętany plik nadal jest dostępny (do ponownego użycia przy zmianie miejsca)."""
        if not self.remembered(role):
            return False
        try:
            info = await self.saf.info(self.uri(role))
        except Exception as e:
            diag.log(self.store, f"{role}: plik niedostępny — {e}")
            return False
        ok = bool(info.get("can_read", True)) and (role == SNAPSHOT or bool(info.get("can_write", True)))
        diag.log(self.store, f"{role}: sprawdzenie — {diag.file_info_text(info)} → {'OK' if ok else 'brak dostępu'}")
        return ok

    # ------------------------------------------------------------------ wybór (raz)

    def expected_name(self, role: str) -> str:
        from mf_mobile.store import BACKUP_NAME

        return {BACKUP: BACKUP_NAME, OPS: sync.ops_file_name(), SNAPSHOT: sync.SNAPSHOT_FILE}[role]

    def warning(self, role: str) -> str:
        return self.store.setting(self._key(role, "warning"))

    async def choose(self, role: str, existing: bool = True, initial_uri: Optional[str] = None) -> bool:
        """Systemowe okno wyboru pliku.

        existing=True (domyślnie): wskazanie ISTNIEJĄCEGO pliku — działa z OneDrive (OneDrive nie pojawia się
        w oknie „Zapisz jako”, ale pojawia się w oknie „Otwórz”); kopia i plik zmian dostają uprawnienie zapisu.
        existing=False: nowy plik w oknie „Zapisz jako” (pamięć telefonu, Dysk Google…)."""
        if not self.available:
            raise FilesError("Zapamiętane pliki działają w aplikacji na Androida.")
        writable = role != SNAPSHOT
        how = "Otwórz" if role == SNAPSHOT or existing else "Zapisz jako"
        diag.log(self.store, f"{role}: okno „{how}”" + (f" (start w folderze {diag.short_uri(initial_uri)})"
                                                       if initial_uri else ""))
        if role == SNAPSHOT or existing:
            info = await self.saf.open_document([], write=writable, initial_uri=initial_uri)
        else:
            info = await self.saf.create_document(self.expected_name(role), "application/octet-stream",
                                                  initial_uri=initial_uri)
        if not info:
            diag.log(self.store, f"{role}: anulowano")
            return False  # anulowano
        diag.log(self.store, f"{role}: wybrano {diag.file_info_text(info)} · adres {diag.short_uri(info.get('uri'))}")
        name = info.get("name") or ""
        suffix = {BACKUP: ".mfx", OPS: ".mfops", SNAPSHOT: ".mfsync"}[role]
        if name and not name.lower().endswith(suffix):
            await self._release(info.get("uri"))
            what = {BACKUP: "kopii (MatrixFinance-kopia.mfx)", OPS: f"zmian telefonu ({sync.ops_file_name()})",
                    SNAPSHOT: f"danych z komputera ({sync.SNAPSHOT_FILE})"}[role]
            diag.log(self.store, f"{role}: zła nazwa „{name}” — odrzucono")
            raise FilesError(f"Wybrano „{name}” — to nie jest plik {what}. Nic nie zapamiętano.")
        if writable and existing and info.get("can_write") is False:
            await self._release(info.get("uri"))
            diag.log(self.store, f"{role}: brak prawa zapisu od dostawcy — odrzucono")
            raise FilesError("Ten plik nie pozwala na zapis z innej aplikacji. Utwórz go ponownie („Utwórz plik”) "
                             "albo wybierz inny dysk.")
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
        st.set_setting(self._key(role, "cloud_modified"), stamp_ms(info.get("modified")))
        warn = ""
        if role == OPS and name and not LIVE_OPS.match(name):
            warn = (f"Nazwa różni się od {sync.ops_file_name()} — komputer po przetworzeniu przeniesie ten plik "
                    "do „przetworzone” i trzeba będzie wskazać go ponownie. Lepiej wskaż plik o dokładnie tej nazwie.")
        elif role == OPS and name != sync.ops_file_name():
            warn = (f"Plik „{name}” (inna nazwa niż {sync.ops_file_name()}) — wymaga programu na komputer 2.3.9 lub "
                    "nowszego (starszy przeniesie go do „przetworzone”).")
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
        for what in ("uri", "name", "authority", "persisted", "error", "ok", "warning", "cloud_modified"):
            self.store.set_setting(self._key(role, what), "")

    # ------------------------------------------------------------------ zapis / odczyt bez pytania

    async def write(self, role: str, data: bytes) -> bytes:
        """Zapis bez pytania + odczyt kontrolny. Zwraca bajty, które naprawdę są w pliku."""
        start = time.monotonic()
        uri = self.uri(role)
        how = ""
        try:
            result = await self.saf.write(uri, data)
            how = _write_note(result)
            if isinstance(result, dict) and result.get("regular"):
                # zwykły plik: rozszerzenie samo obcięło go do długości danych — odczyt kontrolny niepotrzebny
                # (bez dodatkowego otwierania pliku zaraz po zapisie, jak w 1.8.1)
                back = data
            else:
                back = await self.saf.read(uri)  # odczyt kontrolny — czy dostawca zapisał dokładnie to
            if back != data and len(back) > len(data) and back[:len(data)] == data:
                # Dostawca nie obciął pliku (np. OneDrive): na końcu została reszta starej treści. Dopełnienie
                # spacjami do tej samej długości — deszyfrowanie (base64) pomija spacje, więc plik jest poprawny
                # także dla starszych wersji programu na komputerze.
                diag.log(self.store, f"{role}: dostawca nie skrócił pliku ({len(back)} B zamiast {len(data)} B) — "
                                     "dopełniam spacjami")
                data = data + b" " * (len(back) - len(data))
                await self.saf.write(uri, data)
                back = await self.saf.read(uri)
            if back != data:
                diag.log(self.store, f"{role}: UWAGA odczyt kontrolny różny ({len(back)} B, sha "
                                     f"{hashlib.sha256(back).hexdigest()[:10]}) — dostawca podaje inną treść")
        except Exception as e:
            self._fail(role, e, "zapis")
        diag.log(self.store, f"{role}: zapisano {len(data)} B w {time.monotonic() - start:.1f} s "
                             f"(sha {hashlib.sha256(data).hexdigest()[:10]}{how}) → {self.label(role)}")
        self.store.set_setting(self._key(role, "ok"), sync.now_iso())
        self.store.set_setting(self._key(role, "error"), "")
        return data

    async def read(self, role: str) -> bytes:
        start = time.monotonic()
        try:
            data = await self.saf.read(self.uri(role))
        except Exception as e:
            self._fail(role, e, "odczyt")
        raw = bytes(data or b"")
        diag.log(self.store, f"{role}: odczytano {len(raw)} B w {time.monotonic() - start:.1f} s "
                             f"(sha {hashlib.sha256(raw).hexdigest()[:10]}) ← {self.label(role)}")
        self.store.set_setting(self._key(role, "ok"), sync.now_iso())
        self.store.set_setting(self._key(role, "error"), "")
        return raw

    def _fail(self, role: str, e: Exception, what: str = "") -> None:
        diag.log(self.store, f"{role}: BŁĄD {what} — {e.__class__.__name__}: {e}")
        text = str(e)
        if "TYLKO DO ODCZYTU" in text or "EBADF" in text:
            if role == OPS:
                hint = ("aplikacja dysku (np. OneDrive) dała plik tylko do odczytu — dotknij „Utwórz plik zmian "
                        "ponownie”; szczegóły: Ustawienia › Diagnostyka")
            else:
                hint = ("aplikacja dysku (np. OneDrive) daje pliki tylko do odczytu — automatyczna kopia tam nie "
                        "zadziała: „Zmień miejsce” na Dysk Google albo Inne miejsce")
        elif "Security" in text or "Permission" in text or "FileNotFound" in text or "not found" in text.lower():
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
        try:
            return await self._sync(store, report, upload_only, force)
        except Exception as e:
            diag.log(store, f"synchronizacja przerwana: {e.__class__.__name__}: {e}")
            raise

    async def _sync(self, store: Any, report: FilesReport, upload_only: bool, force: bool) -> FilesReport:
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
            diag.log(store, f"synchronizacja: zmian do wysłania {len(pending)}"
                            + (", tylko zapis" if upload_only else "") + (", wymuszona" if force else ""))
            write_error: Optional[FilesError] = None
            if self.remembered(OPS) and (pending or force):  # force: zapis próbny zaraz po wskazaniu pliku
                _, data = store.ops_file()
                try:
                    await self.write(OPS, data)
                except FilesError as e:  # nieudany zapis nie blokuje odczytu danych z komputera
                    if "tylko do odczytu" in str(e):
                        # dysk daje pliki tylko do odczytu (np. nowa aplikacja OneDrive) — zapis nigdy się nie uda:
                        # od teraz zmiany idą przyciskiem „Wyślij zmiany” (Udostępnij), odczyt dalej sam
                        diag.log(store, "plik zmian: dysk daje pliki tylko do odczytu — zmiany z telefonu wysyłane "
                                        "przez Udostępnij (przycisk „Wyślij zmiany”)")
                        self.forget(OPS)
                        self.set_share_mode(True)
                        report.share = len(pending)
                    else:
                        write_error = e
                else:
                    if pending:
                        store.mark_sent()
                    report.uploaded = len(pending)
            if self.share_mode and pending:
                report.share = len(pending)
            if not upload_only and self.remembered(SNAPSHOT):
                await self._pull(store, report, force)
            if write_error is not None:
                store.set_setting(SET_LAST, sync.now_iso())
                raise write_error
        store.set_setting(SET_LAST, sync.now_iso())
        return report

    async def pull(self, force: bool = True) -> FilesReport:
        """Tylko odczyt danych z komputera (krok 1 łączenia — sprawdza też hasło)."""
        report = FilesReport()
        if not self.store.password:
            raise FilesError("Ustaw hasło synchronizacji (to samo co na komputerze).")
        await self._pull(self.store, report, force)
        self.store.set_setting(SET_LAST, sync.now_iso())
        return report

    async def _pull(self, store: Any, report: FilesReport, force: bool) -> None:
        raw = await self.read(SNAPSHOT)
        digest = hashlib.sha256(raw).hexdigest()
        cloud = await self._cloud_modified(SNAPSHOT)
        if not raw:
            diag.log(store, "dane z komputera: plik PUSTY (jeszcze nie pobrany przez aplikację dysku?)")
        elif force or digest != store.setting(SET_SNAPSHOT_DIGEST):
            try:
                result = store.import_snapshot(raw)
            except Exception as e:
                diag.log(store, f"dane z komputera: nie wczytano — {e.__class__.__name__}: {e}")
                raise
            store.set_setting(SET_SNAPSHOT_DIGEST, digest)
            report.downloaded = True
            report.confirmed = result.confirmed
            report.rejected = list(result.rejected) + list(result.failed)
            report.snapshot_at = result.created_at
            diag.log(store, f"dane z komputera wczytane: z {sync.format_stamp(result.created_at)}, "
                            f"potwierdzone {result.confirmed}, ponowione {result.replayed}, "
                            f"odrzucone {len(result.rejected)}, nieudane {len(result.failed)}")
        else:
            diag.log(store, "dane z komputera: bez zmian od ostatniego odczytu"
                            + (f" (plik w telefonie: {cloud})" if cloud else ""))

    async def _cloud_modified(self, role: str) -> str:
        """Data zmiany pliku wg dostawcy (aplikacji dysku w telefonie) — zapamiętana do pokazania na ekranie.
        Starsza niż zapis na komputerze = aplikacja dysku jeszcze nie pobrała nowej wersji."""
        try:
            info = await self.saf.info(self.uri(role))
            stamp = stamp_ms(info.get("modified"))
        except Exception:
            return ""
        self.store.set_setting(self._key(role, "cloud_modified"), stamp)
        return stamp

    def cloud_modified(self, role: str) -> str:
        return self.store.setting(self._key(role, "cloud_modified"))

    async def restore_bytes(self) -> bytes:
        """Bez komputera: zawartość zapamiętanej kopii (do przywrócenia)."""
        return await self.read(BACKUP)

    async def self_test(self) -> List[str]:
        """Diagnostyka: zapis próbny pliku zmian / kopii i odczyt kontrolny (czy dostawca naprawdę zapisuje)."""
        out: List[str] = []
        store = self.store
        if not self.available:
            return ["Zapamiętane pliki działają w aplikacji na Androida."]
        for role in self.roles_for_mode():
            title = {BACKUP: "Kopia", OPS: "Plik zmian telefonu", SNAPSHOT: "Dane z komputera"}[role]
            if not self.remembered(role):
                out.append(f"{title}: wysyłany przyciskiem „Wyślij zmiany” (dysk tylko do odczytu)."
                           if role == OPS and self.share_mode else f"{title}: nie wskazano.")
                continue
            try:
                info = await self.saf.info(self.uri(role))
                out.append(f"{title}: {diag.file_info_text(info)}")
                diag.log(store, f"test {role}: {diag.file_info_text(info)}")
                if role == SNAPSHOT:
                    raw = await self.read(role)
                    if not raw:
                        out.append("   odczyt: plik pusty ✗")
                        continue
                    try:
                        sync._decrypt_json(raw, store.password, sync.SNAPSHOT_FORMAT)
                        out.append(f"   odczyt: {len(raw)} B, hasło pasuje ✓")
                    except Exception as e:
                        out.append(f"   odczyt: {len(raw)} B, NIE da się odszyfrować ✗ ({e})")
                    continue
                data = store.backup_bytes() if role == BACKUP else store.ops_file()[1]
                data = await self.write(role, data)
                back = await self.read(role)
                same = hashlib.sha256(back).digest() == hashlib.sha256(data).digest()
                out.append(f"   zapis {len(data)} B i odczyt kontrolny: {'zgodne ✓' if same else f'RÓŻNE ✗ ({len(back)} B)'}")
                diag.log(store, f"test {role}: zapis+odczyt {'zgodne' if same else 'RÓŻNE'}")
            except Exception as e:
                out.append(f"{title}: błąd — {e}")
                diag.log(store, f"test {role}: błąd — {e}")
        return out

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
                rights += ", zapis ✓" if info.get("can_write", True) else ", zapis ✗ (utwórz plik ponownie)"
            parts.append(rights)
            out.append(" · ".join(parts))
        if not self.store.is_solo:
            pending = len(self.store.pending())
            out.append(f"Zmiany czekające na potwierdzenie komputera: {pending}."
                       + (" Komputer potwierdza je w nowym pliku MatrixFinance.mfsync (program 2.3.1+, folder "
                          "w chmurze zsynchronizowany na komputerze)." if pending else ""))
            if self.store.snapshot_at:
                out.append(f"Wczytane dane z komputera z: {sync.format_stamp(self.store.snapshot_at)}.")
        return out

    def summary(self) -> Dict[str, str]:
        return {r: self.label(r) for r in ROLES if self.remembered(r)}
