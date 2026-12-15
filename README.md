# B3D DayDrive • 0.1 DEV

Bezplatný neoficiálny časozber pre Windows x64, navrhnutý pre 70mai M310 Plus 3K. Videá sa spracúvajú lokálne.

## Spustenie

[SPUSTI_DAYDRIVE.cmd](https://github.com/B3dsk/70mai/releases/download/daydrive-dev/SPUSTI_DAYDRIVE.cmd) ulož samostatne na plochu. Pri prvom štarte potrebuje internet. Verziu START 03 spoznáš podľa textu v okne. Staršie súbory na ploche je potrebné jednorazovo nahradiť. Python netreba.

Spúšťač overuje SHA-256 z GitHub Releases. Novú kópiu označí ako použiteľnú až po otvorení okna. Pri chybe aktualizácie skúša uložené verzie v `%LOCALAPPDATA%\B3D\DayDrive\portable`. Pri štarte bez kontroly internetu použi `SPUSTI_DAYDRIVE.cmd --offline`. Záznamy sa neodosielajú.

### Prenosná verzia

[DayDrive-Windows-x64.zip](https://github.com/B3dsk/70mai/releases/download/daydrive-dev/DayDrive-Windows-x64.zip) rozbaľ celý do nového priečinka. Otvor DayDrive.exe alebo priložený DAYDRIVE_PORTABLE.cmd. Tento lokálny spúšťač musí zostať pri EXE a priečinku _internal. Je vhodný aj na prvé spustenie bez internetu.

### Kontroly pred vydaním

Vetva main publikuje súbory do priebežného vydania daydrive-dev po úspešných testoch Windows. Overujú otvorenie okna, štart z rozbaleného balíka, inštaláciu zo skúšobného ZIP-u, režim offline, odmietnutie neplatného odtlačku, návrat k uloženej verzii a opravu poškodenej kópie. V testoch výpadkov sa nahrádzajú sieťové volania lokálnymi súbormi.

## Časozber

1. Vyber koreň karty, Normal alebo Front. Pri výbere celej karty môžeš vopred pridať Event a Parking. Záznamy udalostí sa môžu prekrývať s jazdou.
2. Vyber dni a cieľovú dĺžku. Predvolené sú všetky dni a dve minúty na deň. Kratšie záznamy sa nenaťahujú.
3. Klikni na Vytvoriť časozber a vyber miesto v počítači mimo vstupného priečinka. Každý deň dostane vlastný MP4 vo Full HD pri 30 fps bez zvuku. Existujúce výstupy sa zachovajú.

Čas začiatku určuje názov v tvare NOYYYYMMDD-HHMMSS-000001F.MP4. Čas kamery musí byť správny. Trvanie číta FFmpeg. Pri polnoci rozdelíme klip na denné úseky iba pri exporte. Originály zostávajú na karte. Prestávky medzi jazdami sa vynechajú. Výstup je zrýchlený prehľad a môže vynechať krátke udalosti.

Pri výbere karty sa vynecháva Photo, Lapse, zadná kamera a skryté náhľady .s_Front. Videá bez rozpoznaného času sa hlásia ako vynechané. Ide o vývojovú verziu testovanú so syntetickými videami. Neodosielaj súkromné zábery do verejného repozitára.

## Vývoj

Použi Python 3.12 a imageio-ffmpeg 0.6.0 alebo systémový FFmpeg s libx264. Testy spustíš cez `python test_drive.py`. FFmpeg je samostatný projekt s vlastnými [licenčnými podmienkami](https://ffmpeg.org/legal.html).
