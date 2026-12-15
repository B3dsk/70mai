# B3D DayDrive • 0.1 DEV

Bezplatný neoficiálny časozber pre Windows x64, navrhnutý pre 70mai M310 Plus 3K. Videá sa spracúvajú lokálne.

## Spustenie

V [GitHub Actions](https://github.com/B3dsk/70mai/actions) vyber úspešný beh a v časti Artifacts stiahni DayDrive. Na stiahnutie sa prihlás na GitHub. Rozbaľ celý ZIP, ponechaj priečinok _internal pri DayDrive.exe a otvor DayDrive.exe.

Zo zdrojového kódu použi Python 3.12 s Tcl/Tk a spusti SPUSTI_DAYDRIVE.cmd. Pri prvom štarte sa cez internet do používateľského prostredia doplní imageio-ffmpeg 0.6.0.

## Časozber

1. Vyber koreň karty, Normal alebo Front. Pri výbere celej karty môžeš vopred pridať Event a Parking. Záznamy udalostí sa môžu prekrývať s jazdou.
2. Vyber dni a cieľovú dĺžku. Predvolené sú všetky dni a dve minúty na deň. Kratšie záznamy sa nenaťahujú.
3. Klikni na Vytvoriť časozber a vyber miesto v počítači mimo vstupného priečinka. Každý deň dostane vlastný MP4 vo Full HD pri 30 fps bez zvuku. Existujúce výstupy sa zachovajú.

Čas začiatku určuje názov v tvare NOYYYYMMDD-HHMMSS-000001F.MP4. Čas kamery musí byť správny. Trvanie číta FFmpeg. Pri polnoci rozdelíme klip na denné úseky iba pri exporte. Originály zostávajú na karte. Prestávky medzi jazdami sa vynechajú. Výstup je zrýchlený prehľad a môže vynechať krátke udalosti.

Pri výbere karty sa vynecháva Photo, Lapse, zadná kamera a skryté náhľady .s_Front. Videá bez rozpoznaného času sa hlásia ako vynechané. Ide o vývojovú verziu testovanú so syntetickými videami. Neodosielaj súkromné zábery do verejného repozitára.

## Vývoj

Použi Python 3.12 a imageio-ffmpeg 0.6.0 alebo systémový FFmpeg s libx264. Testy spustíš cez `python test_drive.py`. FFmpeg je samostatný projekt s vlastnými [licenčnými podmienkami](https://ffmpeg.org/legal.html).
