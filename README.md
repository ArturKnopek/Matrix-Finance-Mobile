# Matrix Finance Mobile (Android, iPhone / iPad)

Budżet domowy połączony z oszczędzaniem kopertowym — **na telefonie, także bez komputera**. Działa na dwa sposoby:

* **Bez komputera** (od wersji 1.3): telefon jest główną bazą. Zakładasz konta, lokaty, kredyty i raty, koperty z budżetami, cele i stałe płatności; aplikacja sama księguje zlecenia, raty i odsetki z lokat. Dane chroni **zaszyfrowana kopia zapasowa** (OneDrive / Pliki), którą w razie potrzeby wczytasz też w programie na komputer.
* **Z programem na komputerze [Matrix Finance](https://github.com/ArturKnopek/Matrix-Finance-TUI)**: główna baza na komputerze, telefon do szybkiego dodawania wydatków; dane łączą się przez **zaszyfrowany plik w Twoim OneDrive** (bez żadnego serwera).

> To osobny projekt. Program na komputer (Linux / Windows z instalatorem) jest w repozytorium **Matrix-Finance-TUI**; oba korzystają z tego samego silnika budżetu (salda, koperty, synchronizacja).

## Instalacja

**Android:** pobierz `MatrixFinance-<wersja>.apk` z zakładki **Releases** i otwórz go na telefonie (Android zapyta o zgodę na instalację z tego źródła).

**iPhone / iPad:** otwórz w **Safari** stronę **https://arturknopek.github.io/Matrix-Finance-Mobile/** → przycisk *Udostępnij* → **„Do ekranu początkowego”**. Na ekranie pojawi się ikona Matrix Finance, a aplikacja uruchamia się jak zwykła (bez paska Safari). Nie trzeba konta deweloperskiego Apple ani komputera. Szczegóły i ograniczenia — niżej.

## Bez komputera — telefon jako główna baza

1. Pierwsze uruchomienie: **„Zacznij — bez komputera”** (albo Ustawienia › Tryb pracy).
2. **Konta:** dotknij konto › *Korekta salda* (stan z banku) albo **„Nowe konto, lokata, kredyt lub raty”** — rodzaj z listy (konto osobiste, oszczędnościowe, Revolut, lokata, obligacje, maklerskie, IKE/IKZE/PPK, kredyt, zakup na raty) albo **własny rodzaj** (nazwa, grupa, cechy). Saldo początkowe zapisuje się bez wpisu w historii.
3. **Koperty:** dotknij kopertę › *Edytuj* — budżet miesięczny, koperta elastyczna (reszta przechodzi na kolejny miesiąc); *Nowa koperta*.
4. **Stałe płatności** (Pulpit › Nadchodzące płatności › *Zarządzaj*): czynsz, rachunki, subskrypcje, pensja, przelew na oszczędności, odkładanie na cel — co tydzień / miesiąc / kwartał / rok.
5. **Cele:** przycisk + na zakładce Cele; dotknij cel › *Edytuj lub usuń*.
6. Zlecenia, raty i lokaty po terminie aplikacja **księguje sama** przy uruchomieniu (także zaległe).
7. **Kopia zapasowa** (ikona chmurki u góry): hasło (min. 6 znaków) i
   * Android: raz wskaż plik kopii w OneDrive (jak wyżej) — **`MatrixFinance-kopia.mfx` zapisuje się sama** po zmianach,
   * iPhone / bez OneDrive: *Zapisz kopię* › Udostępnij › **Zachowaj w Plikach** › OneDrive / iCloud. Aplikacja przypomni, gdy kopia ma ponad 7 dni.
8. **Nowy telefon:** *Przywróć kopię zapasową (.mfx)* na ekranie powitalnym.
9. **Przeniesienie na komputer:** Matrix Finance (PC) › Ustawienia › **Import danych** › plik `.mfx` + hasło. W drugą stronę: na komputerze *Eksport danych* (.mfx), na telefonie *Przywróć z pliku*.

## Nowe w 1.4

* **Analiza i doradca** — Pulpit › „Analiza i doradca”: prognoza wydatków do końca miesiąca, trend 6 miesięcy, wydatki wg kopert, najczęstsze sklepy, wskazówki.
* **Podpowiedzi sklepów** przy dodawaniu wydatku (sklep + koperta + konto jednym dotknięciem).
* **PIN** — Ustawienia › Bezpieczeństwo (blokada przy starcie i po powrocie do aplikacji).
* **Automatyczne odkładanie** — Stałe płatności › „Nowa reguła odkładania” (% wpływu, % wydatku, dopełnianie wydatków do pełnej kwoty).
* **Eksport** — Ustawienia › Eksport: CSV (Excel) i raport miesiąca (druk / PDF).
* Wyszukiwanie we wszystkich miesiącach.

## Co potrafi

| Ekran | Funkcje |
|---|---|
| **Pulpit** | do wydania w kopertach, bilans miesiąca, wydatki, majątek; koperty z paskami (zielony → żółty → czerwony), ostatnie wpisy, nadchodzące płatności, cele |
| **Transakcje** | lista dzień po dniu, wyszukiwanie, filtr (wydatki / dochody / inne), edycja i usuwanie |
| **Koperty** | ile zostało, wykorzystanie, koperty elastyczne (↻), wydatek z koperty, **korekty** („ustaw zostało”, dołóż, odejmij), **przesuwanie między kopertami**, **plan miesiąca** (budżet inny w każdym miesiącu: tylko w tym miesiącu albo na stałe) i **odłóż na oszczędności** (wolne środki i reszty z kopert jednym przelewem na konto oszczędnościowe albo cel) |
| **Konta** | majątek netto, konta wg grup, **przelewy**, **korekta salda**; **kredyty i raty** (grupa Zobowiązania): rata, postęp spłaty, następna rata, nadpłata, „ile zostało” |
| **Cele** | postęp, plan miesięczny, wpłata / wypłata, korekta stanu |
| **+** | nowy wydatek/dochód: kwota, koperta (z informacją ile zostało), konto, sklep, data |

Motywy kolorów jak na komputerze (Matrix, Bursztyn, Cyber, Fiolet, Karmazyn, Mono) i dane przykładowe do wypróbowania.

## Automatycznie w OneDrive — plik wskazujesz raz (Android)

Bez logowania do Microsoft i bez rejestracji: zapisuje **aplikacja OneDrive na telefonie** (systemowe okno plików).
OneDrive **nie pojawia się w oknie „Zapisz jako”**, ale pojawia się w oknie **„Otwórz”** — dlatego aplikacja zapisuje do
**istniejącego pliku**, który wskazujesz raz:

1. Zainstaluj aplikację **OneDrive** i zaloguj się. W OneDrive przy folderze **MatrixFinance** wybierz **„Zawsze zachowuj na tym urządzeniu”** (offline) — wtedy zapis z innych aplikacji działa niezawodnie.
2. **Z komputerem** (*Synchronizacja*, hasło jak na komputerze; program na komputer **2.3.1+**):
   * **Dane z komputera** → *Wybierz plik z komputera (raz)* → menu (trzy kreski) → OneDrive → MatrixFinance → `MatrixFinance.mfsync`,
   * **Zmiany z telefonu** → *1. Utwórz plik w OneDrive (Udostępnij)* → OneDrive → MatrixFinance → Prześlij (pomiń, jeśli plik `telefon-XXXXXX.mfops` już tam jest) → *2. Wskaż plik w OneDrive (raz)* → ten plik.
3. **Bez komputera** (*Kopia zapasowa*): tak samo — *1. Utwórz plik w OneDrive* (`MatrixFinance-kopia.mfx`) → *2. Wskaż plik w OneDrive (raz)*.
4. Gotowe — widać **„Obecna lokalizacja: OneDrive › …”**; aplikacja zaraz robi zapis próbny, a potem **sama nadpisuje plik po każdej zmianie** (kilka zmian = jeden zapis) i wczytuje dane z komputera przy uruchomieniu.

Aplikacja nie pozwoli wskazać złego pliku (np. danych komputera zamiast pliku zmian). *Sprawdź pliki w OneDrive (diagnostyka)* pokazuje, kiedy plik zmienił się w chmurze, jego rozmiar, czy działa odczyt i zapis oraz ile zmian czeka na potwierdzenie komputera. Inne miejsce (pamięć telefonu, Dysk Google): *Nowy plik w innym miejscu…*.

## iPhone — wersja przeglądarkowa (bez App Store)

Apple nie pozwala instalować aplikacji spoza App Store bez płatnego konta deweloperskiego, dlatego na iPhone'a jest **aplikacja w wersji przeglądarkowej** (Python działa w Safari). Od 1.7 to **pełna wersja** — ma wszystkie działy programu na komputer i własny układ w stylu iOS (Android zostaje przy dotychczasowym):
* **Karty:** Pulpit · Transakcje · Koperty · Konta · **Więcej** (Cele, Automaty, Kalendarz, Raporty, Analiza i doradca, Szukaj wszędzie, Kopia / Synchronizacja, Ustawienia, Pomoc). **iPad w poziomie:** menu boczne ze wszystkimi działami.
* **Jak na komputerze:** raporty z archiwizacją i eksportem (druk/PDF, TXT, CSV), kalendarz, wyszukiwanie we wszystkich miesiącach, filtry transakcji, wycena i odsetki kont, zerwanie lokaty, edycja kredytu (rata, termin, liczba rat), tryb stanów początkowych, import CSV, eksport i wczytanie JSON.
* Zamiast użytkowników, hasła logowania i YubiKey: **blokada PIN-em** i **zaszyfrowana kopia zapasowa**.
* **Instalacja:** Safari → https://arturknopek.github.io/Matrix-Finance-Mobile/ → *Udostępnij* → **Do ekranu początkowego**.
* **Dane** zostają na iPhonie (w pamięci tej aplikacji z ekranu początkowego) i są zapisywane po każdej zmianie.
* **Synchronizacja z komputerem — ręcznie:** *Pobierz dane z OneDrive* otwiera aplikację **Pliki** (wybierz OneDrive → MatrixFinance → MatrixFinance.mfsync), *Wyślij zmiany do OneDrive* otwiera *Udostępnij* → **Zachowaj w Plikach** → OneDrive → MatrixFinance. (Aplikacja OneDrive musi być zainstalowana — wtedy jest widoczna w Plikach.)
* Pierwsze uruchomienie trwa dłużej (pobiera się środowisko Pythona, potem jest w pamięci podręcznej).
* **Publikacja strony (jednorazowo, właściciel repozytorium):** Settings → Pages → *Build and deployment* → Source: **GitHub Actions**, potem Actions → „iPhone (wersja webowa)” → *Run workflow*. Każde kolejne uruchomienie (lub tag `v*`) aktualizuje stronę.
* Alternatywa dla zaawansowanych: wersja natywna przez AltStore/SideStore (darmowe Apple ID, odnawianie co 7 dni) — możliwa, ale wymaga komputera; wersja przeglądarkowa jest prostsza.

## Synchronizacja z komputerem przez OneDrive (ręcznie)

```
 KOMPUTER (baza główna)                          TELEFON
 MatrixFinance.mfsync  ──── OneDrive ────▶  „Pobierz dane z OneDrive”
 (zaszyfrowana migawka danych)                  (komplet danych + Twoje niewysłane zmiany)

 dopisuje zmiany (każdą raz) ◀── OneDrive ──  „Wyślij zmiany do OneDrive”
                                              telefon-XXXXXX.mfops (zaszyfrowane operacje)
```

1. **Komputer** (Matrix Finance 2.2.0+): *Ustawienia (9) → Synchronizacja z telefonem → Ustaw synchronizację* — folder w OneDrive (wykrywany automatycznie) i hasło.
2. **Telefon**: zainstaluj aplikację OneDrive i zaloguj się na to samo konto.
3. W aplikacji: *Synchronizacja → Pobierz dane z OneDrive* → OneDrive → `MatrixFinance` → `MatrixFinance.mfsync`, wpisz to samo hasło.
4. Po zmianach na telefonie: *Wyślij zmiany do OneDrive* → w oknie **Udostępnij** wybierz **OneDrive** → folder `MatrixFinance` → *Prześlij*. Plik trafia prosto do chmury (nie do pamięci telefonu). Komputer dopisze zmiany automatycznie (po zalogowaniu, co 2 minuty, `Ctrl+Y`) i zapisze nową migawkę. Gdyby plik trafił do głównego folderu OneDrive, komputer też go znajdzie.

Każda zmiana z telefonu (wydatek, dochód, edycja, usunięcie, przelew, wpłata/wypłata z celu, korekta salda, korekta i przesunięcie w kopertach) ma unikalny identyfikator — komputer stosuje ją **tylko raz**, nawet gdy plik zapiszesz kilka razy. Zmiana, której nie da się wykonać (np. cel usunięty na komputerze), wraca na telefon jako odrzucona z opisem. Dopóki komputer nie potwierdzi zmian, telefon pokazuje je jako „do wysłania” i nie traci ich przy pobieraniu danych.

Pliki są szyfrowane hasłem synchronizacji (AES-128 + HMAC-SHA256, klucz z PBKDF2, 200 000 iteracji).

## Budowanie i rozwój

```bash
pip install "flet[all]==1.1.3" pytest
python -m pytest                 # testy (silnik, synchronizacja z „komputerem”, wszystkie ekrany i formularze)
python tools/web_preview.py      # podgląd w przeglądarce: http://127.0.0.1:8550
MF_FULL=1 python tools/web_preview.py   # podgląd pełnej wersji (jak na iPhonie / iPadzie)
flet build apk                   # APK (Flutter, JDK i Android SDK pobierane automatycznie)
```

APK buduje i testuje na emulatorze GitHub Actions (*Actions → Android (APK)*). Wydanie: *Run workflow* z zaznaczonym „wydanie”. Stały klucz podpisu (aktualizacje bez odinstalowania): `tools/make_keystore.sh` + sekrety repozytorium.

## Struktura

```
app/main.py          punkt wejścia (Flet)
app/mf_mobile/       interfejs: app (nawigacja), store (dane, tryby pracy, kopia), forms (okna operacji),
                     full_shell + full_forms (pełna wersja — iPhone/iPad: układ iOS, działy z komputera),
                     manage (zakładanie kont / kopert / celów / stałych płatności — tryb bez komputera),
                     screens/ (ekrany), theme, ui, saved_files (zapamiętane pliki — Android),
                     web_storage (dane w przeglądarce — iPhone)
app/src/             silnik — KOPIA z Matrix-Finance-TUI (nie edytuj tutaj: tools/update_engine.py)
extensions/flet-saf/ rozszerzenie Androida: plik wybrany raz, zapis bez pytania (Python + Dart + Java)
tests/               testy
tools/               update_engine.py, web_preview.py, make_keystore.sh
```

Licencja MIT.
