# Matrix Finance Mobile (Android, iPhone / iPad)

Budżet domowy połączony z oszczędzaniem kopertowym — **na telefonie, także bez komputera**. Działa na dwa sposoby:

* **Bez komputera** (od wersji 1.3): telefon jest główną bazą. Zakładasz konta, lokaty, kredyty i raty, koperty z budżetami, cele i stałe płatności; aplikacja sama księguje zlecenia, raty i odsetki z lokat. Dane chroni **zaszyfrowana kopia zapasowa** (OneDrive / Pliki), którą w razie potrzeby wczytasz też w programie na komputer.
* **Z programem na komputerze [Matrix Finance](https://github.com/ArturKnopek/Matrix-Finance-TUI)**: główna baza na komputerze, telefon do szybkiego dodawania wydatków; dane łączą się przez **zaszyfrowany plik w Twojej chmurze — Dysk Google, OneDrive albo inne miejsce (Android: wybór dysku raz, potem automatycznie)** (bez żadnego serwera).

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
   * Android: raz wybierz dysk (Dysk Google / OneDrive / inne) — **`MatrixFinance-kopia.mfx` zapisuje się sama** po zmianach,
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

## Synchronizacja z komputerem — wybierasz dysk (Android, od 1.8.1)

Telefon i komputer używają **tego samego folderu w chmurze**: **Dysk Google**, **OneDrive** albo **inne miejsce**
(Dropbox, dysk sieciowy…). Wybierasz go raz, potem wszystko dzieje się samo.

1. **Komputer** (Matrix Finance **2.3.10+**): program dysku (np. „Dysk Google na komputer” albo OneDrive), potem
   *Ustawienia → Synchronizacja z telefonem* → przycisk **DYSK GOOGLE / ONEDRIVE** (folder wpisuje się sam) albo
   **INNY FOLDER**, i hasło. Program zapisuje tam `MatrixFinance.mfsync` i pokazuje, który dysk wybrać na telefonie.
2. **Telefon**: *Synchronizacja* (albo „Połącz z programem na komputerze” przy pierwszym uruchomieniu) → to samo hasło →
   przycisk **tego samego dysku: Dysk Google / OneDrive / Inne miejsce**. Android pozwala aplikacjom wskazywać pliki, nie
   foldery, dlatego są dwa kroki:
   * **„Otwórz”** → menu (trzy kreski) → Twój dysk → MatrixFinance → `MatrixFinance.mfsync` (dane wczytują się od razu
     — to sprawdza też hasło),
   * **plik zmian telefonu** (`telefon-XXXXXX.mfops`) w tym samym folderze — aplikacja dopasowuje ten krok do dysku, na
     którym naprawdę leży plik z komputera: zwykle okno **„Zapisz”** (otwiera się w tym folderze); **OneDrive** nie ma okna
     „Zapisz” dla innych aplikacji, więc raz: **„Utwórz plik”** (Udostępnij › OneDrive › MatrixFinance › Prześlij) i od
     razu **„Wskaż plik”**. Gdy plik już tam jest: *Plik już tam jest — wskaż go*.
3. Gotowe — widać **„Folder: Dysk Google / OneDrive / …”**, przycisk **„Synchronizuj teraz”** i przełącznik
   **„Automatycznie”**: telefon zapisuje swoje zmiany chwilę po każdej zmianie i przy wyjściu z aplikacji, a dane z
   komputera wczytuje przy otwarciu, po powrocie do aplikacji i co 2 minuty. *Zmień dysk / folder* / *Rozłącz* — gdy
   trzeba.
   **OneDrive:** nowa aplikacja OneDrive (dostawca `com.microsoft.skydrive.documents`) daje innym aplikacjom pliki
   **tylko do odczytu**. Wtedy telefon wskazuje tylko `MatrixFinance.mfsync` (dane z komputera wczytują się same),
   a zmiany z telefonu wysyłasz przyciskiem **„Wyślij zmiany”** (Pulpit albo Synchronizacja): Udostępnij › OneDrive ›
   MatrixFinance › Prześlij. Komputer dopisuje taki plik i przenosi go do „przetworzone”. Aplikacja przełącza się na
   ten sposób sama, gdy dysk odrzuci zapis.
4. **Telefon pokazuje starsze dane niż zapisał komputer?** Telefon czyta plik przez aplikację dysku, a ta (zwłaszcza
   OneDrive) potrafi przez jakiś czas podawać starą wersję. Na ekranie Synchronizacja widać **„Plik z komputera w
   telefonie: zmieniony …”** — gdy ta godzina jest wcześniejsza niż zapis na komputerze, dotknij **„Pobierz świeży plik
   z komputera”** (okno plików odświeża folder; pociągnij listę w dół i dotknij `MatrixFinance.mfsync`) albo otwórz
   aplikację dysku na folderze MatrixFinance i wróć.

**Diagnostyka** (Ustawienia › Diagnostyka): dziennik każdego zapisu i odczytu (rozmiar, data zmiany w chmurze, pełny tekst
błędów), **Test plików teraz** (zapis próbny + odczyt kontrolny + sprawdzenie hasła) oraz **Kopiuj / Udostępnij raport**
(bez haseł i kwot) — wystarczy go przesłać, żeby ustalić, gdzie jest problem. Na komputerze: *Ustawienia → Synchronizacja z
telefonem* pokazuje, co program widzi w folderze (pliki telefonu, ich daty i czy są nowe zmiany).

Test na emulatorze (CI, przy każdej kompilacji APK) przechodzi cały obieg: komputer zapisuje dane → telefon łączy się
jednym przyciskiem → wydatek na telefonie zapisuje się sam → komputer go przyjmuje → telefon po powrocie do aplikacji sam
wczytuje nowe dane i zmiana znika z listy „Czeka na komputer”.

### Kopia zapasowa w chmurze (bez komputera, Android)

*Kopia zapasowa* → **„Gdzie zapisywać kopię?”** → **Dysk Google / OneDrive / Inne miejsce** → plik
`MatrixFinance-kopia.mfx` (okno „Zapisz”; OneDrive: „Utwórz plik” przez Udostępnij i „Wskaż plik”). Potem kopia **sama
nadpisuje plik po każdej zmianie**. *Zmień miejsce* — inny dysk albo istniejący plik kopii.

## iPhone — wersja przeglądarkowa (bez App Store)

Apple nie pozwala instalować aplikacji spoza App Store bez płatnego konta deweloperskiego, dlatego na iPhone'a jest **aplikacja w wersji przeglądarkowej** (Python działa w Safari). Od 1.7 to **pełna wersja** — ma wszystkie działy programu na komputer i własny układ w stylu iOS (od 1.8 te same działy ma Android, z paskiem w stylu Androida):
* **Karty:** Pulpit · Transakcje · Koperty · Konta · **Więcej** (Cele, Automaty, Kalendarz, Raporty, Analiza i doradca, Szukaj wszędzie, Kopia / Synchronizacja, Ustawienia, Pomoc). **iPad w poziomie:** menu boczne ze wszystkimi działami.
* **Jak na komputerze:** raporty z archiwizacją i eksportem (druk/PDF, TXT, CSV), kalendarz, wyszukiwanie we wszystkich miesiącach, filtry transakcji, wycena i odsetki kont, zerwanie lokaty, edycja kredytu (rata, termin, liczba rat), tryb stanów początkowych, import CSV, eksport i wczytanie JSON.
* Zamiast użytkowników, hasła logowania i YubiKey: **blokada PIN-em** i **zaszyfrowana kopia zapasowa**.
* **Instalacja:** Safari → https://arturknopek.github.io/Matrix-Finance-Mobile/ → *Udostępnij* → **Do ekranu początkowego**.
* **Dane** zostają na iPhonie (w pamięci tej aplikacji z ekranu początkowego) i są zapisywane po każdej zmianie.
* **Synchronizacja z komputerem — ręcznie:** *Pobierz dane z OneDrive* otwiera aplikację **Pliki** (wybierz OneDrive → MatrixFinance → MatrixFinance.mfsync), *Wyślij zmiany do OneDrive* otwiera *Udostępnij* → **Zachowaj w Plikach** → OneDrive → MatrixFinance. (Aplikacja OneDrive musi być zainstalowana — wtedy jest widoczna w Plikach.)
* Pierwsze uruchomienie trwa dłużej (pobiera się środowisko Pythona, potem jest w pamięci podręcznej).
* **Publikacja strony (jednorazowo, właściciel repozytorium):** Settings → Pages → *Build and deployment* → Source: **GitHub Actions**, potem Actions → „iPhone (wersja webowa)” → *Run workflow*. Każde kolejne uruchomienie (lub tag `v*`) aktualizuje stronę.
* Alternatywa dla zaawansowanych: wersja natywna przez AltStore/SideStore (darmowe Apple ID, odnawianie co 7 dni) — możliwa, ale wymaga komputera; wersja przeglądarkowa jest prostsza.

## Jak działa synchronizacja (iPhone: ręcznie przez OneDrive / Pliki)

```
 KOMPUTER (baza główna)                          TELEFON
 MatrixFinance.mfsync  ── Dysk Google / OneDrive ──▶  Android: sam (otwarcie, powrót, co 2 min)
 (zaszyfrowana migawka danych)                          iPhone: „Pobierz dane z OneDrive”

 dopisuje zmiany (każdą raz) ◀── Dysk Google / OneDrive ──  Android: sam (po każdej zmianie)
                                                         iPhone: „Wyślij zmiany do OneDrive”
                                          telefon-XXXXXX.mfops (zaszyfrowane operacje)
```

iPhone:

1. **Komputer** (Matrix Finance 2.2.0+): *Ustawienia (9) → Synchronizacja z telefonem → Ustaw synchronizację* — folder w OneDrive (wykrywany automatycznie) i hasło.
2. **iPhone**: zainstaluj aplikację OneDrive i zaloguj się na to samo konto.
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
