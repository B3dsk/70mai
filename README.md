# B3D DayDrive • 0.4.1 DEV

Bezplatný neoficiálny časozber pre Windows x64, navrhnutý pre 70mai M310 Plus 3K. Videá sa spracúvajú lokálne.

## Spustenie

[SPUSTI_DAYDRIVE.cmd](https://github.com/B3dsk/70mai/releases/download/daydrive-dev/SPUSTI_DAYDRIVE.cmd) ulož samostatne na plochu. Pri prvom štarte potrebuje internet. Verziu START 03 spoznáš podľa textu v okne. Staršie súbory na ploche je potrebné jednorazovo nahradiť. Python netreba.

Spúšťač overuje SHA-256 z GitHub Releases. Novú kópiu označí ako použiteľnú až po otvorení okna. Pri chybe aktualizácie skúša uložené verzie v `%LOCALAPPDATA%\B3D\DayDrive\portable`. Pri štarte bez kontroly internetu použi `SPUSTI_DAYDRIVE.cmd --offline`. Záznamy sa neodosielajú.

### Prenosná verzia

[DayDrive-Windows-x64.zip](https://github.com/B3dsk/70mai/releases/download/daydrive-dev/DayDrive-Windows-x64.zip) rozbaľ celý do nového priečinka. Otvor DayDrive.exe alebo priložený DAYDRIVE_PORTABLE.cmd. Tento lokálny spúšťač musí zostať pri EXE a priečinku _internal. Je vhodný aj na prvé spustenie bez internetu.

### Kontroly pred vydaním

Vetva main publikuje súbory do priebežného vydania daydrive-dev po úspešných testoch Windows. Overujú otvorenie okna, štart z rozbaleného balíka, inštaláciu zo skúšobného ZIP-u, režim offline, odmietnutie neplatného odtlačku, návrat k uloženej verzii a opravu poškodenej kópie. V testoch výpadkov sa nahrádzajú sieťové volania lokálnymi súbormi.

## Časová os

Vyber jeden deň a klikni na **Časová os**. Predvolene sa otvorí **Celý deň**. Tlačidlo **Náhľad dňa** prehráva videá za sebou bez zvuku a bez čakania počas prestávok medzi jazdami. Auto cieli na približne desať minút pri dlhých záznamoch. Rýchlosť závisí aj od čítania karty a dekódovania. Klikni na os pre presun bez zmeny výrezu. Pri prehrávaní vidíš pozíciu na osi aj čas podľa názvu súboru. V zozname nad náhľadom môžeš vybrať aj jednotlivé video. Potiahni ľavú a pravú značku alebo uprav časy od začiatku záznamov dňa (pri jednom videu od začiatku súboru) v tvare HH:MM:SS.mmm. Náhľad ukazuje snímku pri upravovanej hranici.

**Pridať úsek** uloží odkaz na originál a časový rozsah iba do ukončenia aplikácie. Karta musí zostať dostupná. **Prehrať** spustí v editore označený rozsah aj bez pridania do zoznamu. Začne pri ľavej značke a skončí pri pravej. Auto tu znamená 1× bez zvuku. Po pauze môžeš pokračovať. Posun žltých značiek zruší výber položky v zozname. Dvojklik na uložený úsek otvorí dočasný výrez v predvolenom prehrávači, rovnako ako prehratie položky z iného dňa. **Export MP4** uloží vybraný úsek aj so zvukom, ak je vo videu, mimo zdrojového priečinka. Pri výreze cez viac súborov sa obraz zjednotí na Full HD 30 fps a zvukové medzery sa doplnia tichom. Na dočasné súbory potrebuješ voľné miesto v cieľovom priečinku. Hranice videa závisia od snímkovej frekvencie. **Odobrať** odstráni len položku zo zoznamu.

## Náhľad a možné kolízie

Vyber jeden deň. Náhľad dňa vytvorí v dočasnom priečinku MP4 s rozlíšením 640 × 360 a otvorí ho v predvolenom prehrávači. Maximálna dĺžka je 10 minút. Čas spracovania závisí od počítača a karty.

Vyhľadať situácie kontroluje načítané klipy pri 6 snímkach za sekundu. Označuje prudké otrasy, rýchle rozbiehanie obrazu do strán a náhle zmeny v strede. Pri načítaní Event zaradí aj stred označených klipov. Nálezy môžu byť chybné a skutočná nehoda môže chýbať. Výber nie je potvrdenie kolízie. Pri výreze sa použije dostupných 10 sekúnd pred aj po udalosti a pridá sa najviac 6 sekúnd deja pri polovičnej rýchlosti s oranžovým pásikom. Výrez je bez zvuku. Zachovaj si originály.

Skryť deň odstráni iba riadok do ďalšieho načítania. Zmazať deň po potvrdení natrvalo odstráni dostupné načítané zdrojové súbory vrátane vybraných udalostí a parkovania. Pri spracovaní a po exporte daného dňa v aktuálnom spustení je vypnuté. Súbory cez polnoc a zmenené súbory preskočí. Náhľad nič nemaže.

## Časozber

1. Vyber koreň karty, Normal alebo Front. Pri výbere celej karty môžeš vopred pridať Event a Parking. Záznamy udalostí sa môžu prekrývať s jazdou.
2. Vyber dni a cieľovú dĺžku. Predvolené sú všetky dni a desať minút na deň. Kratšie záznamy sa nenaťahujú.
3. Klikni na Vytvoriť časozber a vyber miesto v počítači mimo vstupného priečinka. Každý deň dostane vlastný MP4 vo Full HD pri 30 fps bez zvuku. Existujúce výstupy sa zachovajú.

Čas začiatku určuje názov v tvare NOYYYYMMDD-HHMMSS-000001F.MP4. Čas kamery musí byť správny. Trvanie číta FFmpeg. Pri polnoci rozdelíme klip na denné úseky iba pri exporte. Originály zostávajú na karte. Prestávky medzi jazdami sa vynechajú. Výstup je zrýchlený prehľad a môže vynechať krátke udalosti.

Pri výbere karty sa vynecháva Photo, Lapse, zadná kamera a skryté náhľady .s_Front. Videá bez rozpoznaného času sa hlásia ako vynechané. Ide o vývojovú verziu testovanú so syntetickými videami. Neodosielaj súkromné zábery do verejného repozitára.

## Vývoj

Použi Python 3.12, numpy 2.3.5 a imageio-ffmpeg 0.6.0 alebo systémový FFmpeg s libx264. Testy spustíš cez `python test_drive.py`. FFmpeg je samostatný projekt s vlastnými [licenčnými podmienkami](https://ffmpeg.org/legal.html).
