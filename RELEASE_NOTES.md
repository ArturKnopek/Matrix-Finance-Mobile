## Matrix Finance Mobile — Android

**Nowe w 1.8.5 — OneDrive: dane z komputera same, zmiany z telefonu przyciskiem „Wyślij zmiany”:**
* Nowa aplikacja OneDrive na Androidzie (dostawca `com.microsoft.skydrive.documents`) daje innym aplikacjom każdy
  plik **tylko do odczytu** (kopia z pamięci podręcznej) — zapis pliku zmian nie może się udać, niezależnie od
  sposobu. Do 4 grudnia OneDrive używał starego dostawcy, który pozwalał na zapis.
* Teraz z OneDrive: łączenie to tylko wskazanie `MatrixFinance.mfsync` (bez kroku z plikiem zmian); dane z komputera
  wczytują się same; zmiany z telefonu — przycisk **„Wyślij zmiany”** (Pulpit od razu otwiera Udostępnij, albo
  Synchronizacja): Udostępnij › OneDrive › MatrixFinance › Prześlij. Plik ma jednorazową nazwę, komputer go dopisuje
  i przenosi do „przetworzone” (program na komputer bez zmian).
* Istniejące połączenie przełącza się samo, gdy dysk odrzuci zapis (zamiast czerwonego błędu).
* Dysk Google / inne miejsca — bez zmian (plik zmian zapisywany automatycznie).

**Nowe w 1.8.4 — zapis do OneDrive jak w 1.8.1:**
* Zapis pliku zmian znów najpierw dokładnie tak jak w 1.8.1 (wtedy z OneDrive działał), z obcięciem starej
  końcówki. Bez prośby o odświeżenie pliku przed odczytem i bez dodatkowego otwierania pliku zaraz po zapisie
  (zmiany wprowadzone w 1.8.2).
* Diagnostyka pokazuje, co dokładnie dała aplikacja dysku: zwykły plik czy potok, tylko do odczytu czy do zapisu.
* Czytelny komunikat zamiast długiego błędu i przycisk **„Utwórz plik zmian ponownie”**.
* Wycofana wskazówka „Zawsze zachowuj na tym urządzeniu” dla OneDrive — może powodować pliki tylko do odczytu.

**Nowe w 1.8.3 — poprawka zapisu w OneDrive:**
* Naprawiony błąd z 1.8.2: „write failed: EBADF (Bad file descriptor)” przy zapisie pliku zmian w OneDrive.
  OneDrive dla części trybów otwarcia daje plik tylko do odczytu — teraz każdy tryb jest sprawdzany prawdziwym
  zapisem, a przy błędzie aplikacja próbuje następnego (jak w 1.8.1, ale z obcięciem starej końcówki).
* Nieudany zapis pliku zmian nie blokuje już wczytania danych z komputera (zmiana z telefonu czeka i idzie przy
  następnej synchronizacji).
* Dziennik diagnostyki pokazuje tryb zapisu i ewentualne nieudane próby.

**Nowe w 1.8.2 — poprawki dla OneDrive:**
* **Plik zmian telefonu nie jest już psuty przy krótszym zapisie.** OneDrive w telefonie nie skracał pliku przy
  nadpisaniu — gdy nowa treść była krótsza, na końcu zostawała reszta starej i komputer nie mógł odczytać pliku.
  Teraz plik jest jawnie obcinany, a po każdym zapisie jest odczyt kontrolny; gdy dostawca mimo to zostawi
  końcówkę, aplikacja dopełnia plik spacjami (odszyfrowanie je pomija — działa też ze starszym programem na komputer).
* **Widać, którą wersję pliku z komputera podaje aplikacja dysku**: „Plik z komputera w telefonie: zmieniony …”
  (Synchronizacja, raport diagnostyki, dziennik).
* **„Pobierz świeży plik z komputera”** — okno plików odświeża folder u dostawcy i wczytuje najnowszą wersję, gdy
  aplikacja dysku w telefonie (np. OneDrive) trzyma jeszcze starą. Przed każdym odczytem aplikacja prosi też
  dostawcę o odświeżenie pliku.

**Nowe w 1.8.1 — wybór dysku zamiast jednego dysku na sztywno:**
* **Synchronizacja z komputerem** i **kopia zapasowa**: przyciski **Dysk Google · OneDrive · Inne miejsce** (Dropbox,
  pamięć telefonu, karta SD…). Kroki dopasowują się do dysku, na którym naprawdę leży wskazany plik: zwykle okno
  „Zapisz”; **OneDrive** (nie ma okna „Zapisz” dla innych aplikacji) — raz „Utwórz plik” przez Udostępnij i od razu
  „Wskaż plik”. Zawsze można też wskazać plik, który już jest w folderze.
* *Zmień dysk / folder* (synchronizacja) i *Zmień miejsce* (kopia) — wybór innego dysku albo istniejącego pliku.
* iPhone: uniwersalne przyciski „Pobierz dane z komputera” / „Wyślij zmiany na komputer” (Pliki › Twój dysk).
* Program na komputer **2.3.10**: ten sam wybór dysku przyciskami w *Synchronizacja z telefonem*.

**Nowe w 1.8.0 — synchronizacja z komputerem jednym przyciskiem (Dysk Google) i pełna wersja na Androidzie:**
* **Jeden przycisk „Wskaż folder na Dysku Google”** (Synchronizacja): wskazujesz folder synchronizacji raz — dwa
  systemowe okna, bo Dysk Google na Androidzie pozwala wskazywać pliki, nie foldery: *Otwórz* `MatrixFinance.mfsync`
  (dane z komputera wczytują się od razu i sprawdzają hasło) → *Zapisz* `telefon-XXXXXX.mfops` w tym samym folderze
  (okno otwiera się w nim samo). Potem przycisk zmienia się na **„Synchronizuj teraz”**, obok przełącznik
  **„Automatycznie”**, *Zmień folder* i *Rozłącz*.
* **Synchronizacja naprawdę automatyczna:** zapis zmian chwilę po każdej zmianie i od razu przy wyjściu z aplikacji;
  odczyt danych z komputera przy uruchomieniu, **po każdym powrocie do aplikacji** i **co 2 minuty**, gdy jest
  otwarta. Ręczne „Wyślij zmiany” / „Pobierz dane” na Androidzie usunięte.
* **Diagnostyka** (Ustawienia › Diagnostyka): dziennik każdego kroku synchronizacji (który plik, ile bajtów, data
  zmiany w chmurze, uprawnienia, pełny tekst błędów), **Test plików teraz** (zapis próbny, odczyt kontrolny, sprawdzenie
  hasła) i **Kopiuj / Udostępnij raport** — bez haseł i kwot.
* **Pełna wersja także na Androidzie** — wszystkie działy jak na iPhonie i na komputerze: pasek *Pulpit · Transakcje ·
  Koperty · Konta · Więcej* (Cele, Automaty, Kalendarz, Raporty z archiwizacją i eksportem, Analiza i doradca, Szukaj
  wszędzie, Synchronizacja / Kopia, Ustawienia, Pomoc), wycena i odsetki kont, zerwanie lokaty, edycja kredytu, import
  CSV, eksport i wczytanie JSON, tryb stanów początkowych. Wygląd w stylu Androida.
* **Wymagany program na komputer 2.3.9** (Dysk Google wykrywany sam, np. `G:\Mój dysk\MatrixFinance`; diagnostyka
  folderu w ustawieniach synchronizacji; plik telefonu z dopiskiem „(1)” od Dysku Google zostaje na miejscu).
* Test na emulatorze przechodzi cały obieg telefon ↔ komputer (połączenie jednym przyciskiem, zmiana na telefonie,
  przyjęcie przez komputer, automatyczne wczytanie nowych danych po powrocie do aplikacji).

**Nowe w 1.7.0 — iPhone / iPad: pełna wersja (wszystkie działy programu na komputer, bez komputera):**
* **Nowy układ na iPhonie** (Android bez zmian): pasek kart *Pulpit · Transakcje · Koperty · Konta · Więcej*, duże
  tytuły i grupy w stylu iOS, przycisk „Wróć”, miesiąc w pigułce (dotknij — wybór roku i miesiąca). **iPad** w poziomie:
  menu boczne ze wszystkimi działami.
* **Więcej**: Cele, **Automaty** (stałe płatności i automatyczne odkładanie), **Kalendarz** (wydatki dzień po dniu,
  raty, koniec lokat, wpływy; dodawanie wpisu w wybranym dniu), **Raporty** (bilans, efektywność, trend 6 miesięcy,
  TOP koperty i sklepy, filtr konta; druk / PDF, TXT, CSV miesiąca i całości, **archiwizacja miesiąca**), Analiza i
  doradca, **Szukaj wszędzie** (transakcje ze wszystkich miesięcy, konta, koperty, cele, płatności), Pomoc.
* **Transakcje**: filtr koperty i konta (także we wszystkich miesiącach).
* **Konta jak na komputerze**: wycena (inwestycje), dopisanie odsetek / zysku z podpowiedzią kwoty, wpłata zewnętrzna
  (IKE/IKZE/PPK), zerwanie lokaty, edycja (nazwa, bank, oprocentowanie, podatek, limit wpłat, wliczanie do majątku,
  odnawianie lokaty), **zmiana raty, terminu i liczby rat kredytu**, korekta salda bez wpisu w historii.
* **Ustawienia**: miesiąc roboczy, pomijanie potwierdzenia usuwania, **tryb stanów początkowych** i „Ustaw salda kont
  i celów…” naraz, eksport raportu TXT i danych JSON, **import transakcji z CSV** (z banku / Excela), wczytanie danych
  JSON lub kopii .mfx. Reguły automatycznego odkładania można edytować.
* Czego nie ma na iPhonie (zastępuje to blokada PIN-em i zaszyfrowana kopia): użytkownicy, hasło logowania, szyfrowanie
  bazy i YubiKey.

**Nowe w 1.6.1:** automatyczne odkładanie — nowy rodzaj **„Procent każdego wydatku”** (np. 10%: zakup za 200 zł odkłada 20 zł na konto oszczędnościowe albo cel); zaokrąglanie nazywa się teraz **„Dopełnij wydatek do pełnej kwoty”** (pole „Dopełniaj do pełnych … zł”). Reguły działają też dla zleceń stałych. Silnik zgodny z programem na komputer 2.3.8.

**Nowe w 1.6.0:**
* **Budżet koperty inny w każdym miesiącu** — np. Miasto zwykle 50 zł, a w miesiącu z zaplanowanym wyjściem 100 zł.
  Koperty › **Plan miesiąca**: budżety wszystkich kopert oglądanego miesiąca w jednym oknie (z sumą i kwotą do
  rozdysponowania), zapis „tylko w tym miesiącu” albo „na stałe od tego miesiąca”. W edycji koperty pole „Zmiana budżetu
  obowiązuje”: tylko w tym miesiącu / na stałe / we wszystkich miesiącach. (Bez komputera; z komputerem budżety ustawiasz
  w programie na komputer.)
* **Odłóż na oszczędności** (Koperty › Odłóż albo dotknij kopertę): wolne środki i reszty z kopert jednym przelewem na
  konto oszczędnościowe albo cel — z kopert znika odłożona kwota, a „do rozdysponowania” maleje. Z koperty elastycznej
  (↻) możesz odłożyć część — widać, ile przejdzie na kolejny miesiąc. Przelew na konto oszczędnościowe ma pole
  **„Z koperty”**. Działa też z komputerem (wymagany program na komputer 2.3.7).
* „Do rozdysponowania” = przychody − budżety − korekty − **odłożone**; zwrot w kopercie wraca do koperty (nie liczy się
  dwa razy), odsetki z lokaty nie są liczone podwójnie. Silnik zgodny z programem na komputer 2.3.7.

**Nowe w 1.5.2:** **„Do wydania”** = ile zostało z planu na ten miesiąc (plan z kopert: budżety + przeniesione + korekty, minus wydatki; przekroczenia zmniejszają), pod spodem plan. Koperty elastyczne: pole **„Przenoś od miesiąca”** (domyślnie oglądany miesiąc) — np. prąd 100 zł/mies. płacony co 2 miesiące daje 200 zł w miesiącu płatności. Silnik zgodny z programem na komputer 2.3.2.

**Nowe w 1.5.1:** zapis do **OneDrive** działa przez **wskazanie istniejącego pliku** (OneDrive nie pojawia się w oknie
„Zapisz jako”, ale jest w oknie „Otwórz”): *1. Utwórz plik w OneDrive (Udostępnij)* → *2. Wskaż plik w OneDrive (raz)* —
dla pliku zmian telefonu i dla kopii. Zapis próbny zaraz po wskazaniu, ochrona przed wskazaniem złego pliku, przycisk
*Sprawdź pliki w OneDrive (diagnostyka)*. Zalecane: w aplikacji OneDrive folder MatrixFinance „Zawsze zachowuj na tym urządzeniu”.

**Nowe w 1.5:** **OneDrive bez wybierania plików — bez Azure i bez logowania.** Na Androidzie miejsce wybierasz
**raz** w systemowym oknie (np. OneDrive › MatrixFinance), a aplikacja zapamiętuje plik i **sama go nadpisuje po każdej
zmianie** (kilka zmian = jeden zapis); widać „Obecna lokalizacja: OneDrive › …”. Bez komputera: kopia
`MatrixFinance-kopia.mfx`; z komputerem: plik zmian telefonu + dane z komputera (wczytywane przy uruchomieniu — wymagany
program na komputer 2.3.1). Usunięto połączenie przez Microsoft / Azure (Client ID). Jeśli zapis nie dociera do OneDrive:
w aplikacji OneDrive ustaw folder MatrixFinance „Zawsze zachowuj na tym urządzeniu”.

**Nowe w 1.4:**
* **Analiza i doradca** (Pulpit › „Analiza i doradca”): tempo wydatków i prognoza do końca miesiąca, trend 6 miesięcy
  (przychody / wydatki / ile odłożono), wydatki wg kopert, gdzie wydajesz najwięcej, wskazówki doradcy.
* **Szybsze dodawanie**: podpowiedzi ostatnich sklepów — jedno dotknięcie wpisuje sklep, kopertę i konto; po wpisaniu
  znanego sklepu koperta ustawia się sama.
* **Blokada PIN-em** (Ustawienia › Bezpieczeństwo): przy uruchomieniu i po powrocie do aplikacji; zapomniany PIN —
  odblokowanie hasłem kopii zapasowej.
* **Automatyczne odkładanie** (Stałe płatności): % każdego wpływu albo zaokrąglanie wydatków na cel / konto.
* **Eksport** (Ustawienia › Eksport): transakcje do Excela (CSV) i raport miesiąca do druku / PDF.
* Wyszukiwanie we wszystkich miesiącach (Transakcje › wpisz szukany tekst › przełącznik).
* Niezawodność: dane na iPhonie zapisują się w skompresowanej postaci (≈3× mniej miejsca) z ostrzeżeniem, gdyby zapis
  się nie udał; zaległe płatności księgują się także wtedy, gdy aplikacja jest otwarta przez noc; „Zapisz kopię”
  działa również tam, gdzie „Udostępnij” jest niedostępne; szybsze odświeżanie ekranów.

**Nowe w 1.3:** **działa bez komputera.** Na ekranie powitalnym „Zacznij — bez komputera”: telefon jest główną bazą —
zakładasz konta (także lokaty, obligacje, inwestycje, własne rodzaje), **kredyty i zakupy na raty**, koperty z budżetami,
cele i **stałe płatności** (czynsz, rachunki, pensja, odkładanie); zlecenia, raty i lokaty telefon księguje sam.
Dane chroni **zaszyfrowana kopia zapasowa** `MatrixFinance-kopia.mfx`: na Androidzie z OneDrive zapisuje się sama, na
iPhonie — Udostępnij › Zachowaj w Plikach. Kopię wczytasz na nowym telefonie albo w programie na komputer
(Ustawienia › Import danych). Tryb z komputerem działa jak dotąd (Ustawienia › Tryb pracy).
**iPhone:** ta sama wersja — https://arturknopek.github.io/Matrix-Finance-Mobile/ (Safari › Udostępnij › Do ekranu początkowego).

**Nowe w 1.2.1:** poprawiony układ ekranu Synchronizacja na wąskich telefonach (opis przełącznika
„Automatycznie” i przycisk „Zapamiętaj folder” nie są już ucinane).

**Nowe w 1.2:** OneDrive **bez wybierania plików** — połączenie z kontem Microsoft raz, zapamiętana lokalizacja
(„Obecna lokalizacja: OneDrive › MatrixFinance”), zapis zawsze do tego samego pliku, synchronizacja automatyczna
(przy uruchomieniu i po każdej zmianie) albo przyciskiem (od 1.5 — bez Client ID, przez zapamiętane pliki). **iPhone:** wersja przeglądarkowa — Safari → https://arturknopek.github.io/Matrix-Finance-Mobile/
→ Udostępnij → „Do ekranu początkowego”.

**Nowe w 1.1:** wysyłanie zmian **prosto do OneDrive** (okno „Udostępnij” → OneDrive → folder MatrixFinance — plik
nie zostaje w pamięci telefonu), kredyty i zakupy na raty w Kontach (rata, postęp, nadpłata), silnik zgodny z
programem na komputer **2.3.0** (zalecana aktualizacja komputera).

Pobierz **`MatrixFinance-<wersja>.apk`** (poniżej, w sekcji *Assets*) na telefon i otwórz plik.
Android zapyta o zgodę na instalację z tego źródła (np. z przeglądarki lub menedżera plików) — zezwól.

**Co potrafi**
* pulpit: do wydania w kopertach, bilans miesiąca, majątek, koperty z paskami, ostatnie wpisy, cele,
* szybkie dodawanie wydatków i dochodów (koperta pokazuje, ile w niej zostało),
* koperty: korekta „zostało”, dołożenie/odjęcie, przesunięcie między kopertami,
* konta: przelewy i korekty sald; cele: wpłaty, wypłaty, korekty,
* motywy kolorów jak w programie na komputerze, dane przykładowe do wypróbowania.

**Synchronizacja z komputerem (OneDrive)**
1. Na komputerze (Matrix Finance 2.3.1): Ustawienia → Synchronizacja z telefonem → folder w OneDrive + hasło.
2. Na telefonie: aplikacja OneDrive zalogowana na to samo konto; w Synchronizacji to samo hasło.
3. **Android — automatycznie:** „Wybierz plik z komputera (raz)” → OneDrive → MatrixFinance → `MatrixFinance.mfsync`
   i „Wybierz miejsce pliku zmian (raz)” → ten sam folder. Potem telefon sam wczytuje dane i zapisuje zmiany.
4. **Ręcznie / iPhone:** „Pobierz dane z OneDrive” (wybierz plik) i „Wyślij zmiany do OneDrive” (Udostępnij → OneDrive).

Pliki synchronizacji są szyfrowane (AES) hasłem synchronizacji. Zalecany Android 9 lub nowszy.
