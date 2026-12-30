# Challenge Mode: hogyan fut, és mit bír el

Mérés: 2026. december 24., i5-13450HX, RTX 4050 Laptop, Windows 11, OpenGL, 3× supersampling, élsimítás, 1280 képpontos ablak.
A mért program a Release beállításaival készült, csak a mérőport maradt benne (`workspace/perf-build.py`, `dev/build/perf`).

Jelölés: **mért** = ezen a gépen lemérve; **becslés** = a mért számokból következtetve, valódi gyenge gépen vagy konzolon nem próbáltam.

## Hogyan fut

A játék az eredeti PS1-program gépi kódra fordított változata, 60 képkocka/másodperccel. Egy képre 16,67 ms jut. A Challenge Mode ehhez ad hozzá:

1. **Menü.** A listát és az eredményeket egy 854 × 480-as vászonra rajzolja a PC processzora, a kész kép a videokártyára kerül. Újrarajzolás csak változáskor kell.
2. **Indítás.** A küldetés kijelöli az ellenfelet, a pályát és a ruhát, a harcot a Tournament Mode indítja. A betöltés ugyanaz, mint ott.
3. **Harc.** Képenként egyszer fut a szabályellenőrzés (`challenge_frame`): néhány összehasonlítás a két életen, a találatokon és az időn. Az idő csak a FIGHT felirat után számít. Sorozatnál a meccsek ideje összeadódik.
4. **HUD.** A küldetés neve, az idő és a számlálók kiírása.
5. **Vége.** Eredmény, érem, mentés egy kis szövegfájlba (`challenge-v1.txt`, a mostani 5 KB).

## Mért képkockaidők

CPU-idő képenként ezredmásodpercben. „Késő”: a kép 20 ms-nál tovább tartott.

| Helyzet | Közép | 99% ez alatt | Késő képek |
|---|---:|---:|---:|
| Főmenü | 6,6 | 15,3 | 0 / 180 |
| Challenge nyitóoldal | 9,4 | 25,2 | 2 / 181 |
| Lista, áll | 9,1 | 18,9 | 0 / 362 |
| Lista, görgetés | 9,5 | 19,1 | 3 / 861 |
| Harc (6, 16, 21, 23, 32, 40. küldetés) | 8,1–10,5 | 15–21 | 0–4 / kb. 370 |
| Tournament-harc, összehasonlításul | 7,8 | 13,6 | 2 / 561 |

A videokártya 1–3 ms-ot dolgozott képenként. Harc közben a játék szála az idő kb. 41%-ában várakozott, a listában 50%-ában.

### Akadások

- **A KO után egyszer, meccsenként: 70–95 ms.** Egyetlen, nagyon hosszú rajzlistájú kép. A sima Tournamentben is megvan, tehát nem a Challenge okozza. A saját listabejáróink ebből kb. 12 ms-ot visznek el, a többi az Expanded és a játék rajzolása.
- **Betöltéskor egyszer: kb. 85 ms.** Egy mintában ebből 61 ms az Expanded pályaolvasója volt (`pack_far_mean`, `src/tekken3_arcade_stages.c`), amely minden betöltésnél újraszámolja a távoli háttér átlagszínét. Töltőképernyőn történik.
- **Az első hosszú mérésben az első két harc körül sok 60–300 ms-os, egyszer 1,2 s-os kép volt.** A megismételt mérésben, kétszer ugyanazzal a két harccal, nem jött elő. Az okát nem tudom biztosan; lehet első futás utáni gyorsítótár-töltés vagy háttérmunka a gépen.

## Gyenge PC

**Mért közelítés:** a játékot a processzor négy lassabb (E) magjára kötöttem, a videokártya maradt.

| Helyzet | Közép | 99% ez alatt | Késő képek |
|---|---:|---:|---:|
| Lista, görgetés | 11,2 | 20,6 | 28 / 889 |
| Harc (1, 16, 40. küldetés) | 11,9–13,9 | 18–21 | 1–10 / kb. 370 |
| Betöltés | 15,4 | 23,4 | 32 / 993 |

A harc itt is tartja a 60 FPS-t, de kevés a tartalék, ezért időnként kimarad egy kép.

| Gép | Várható eredmény (becslés) |
|---|---|
| Az utóbbi évek középkategóriás processzora, külön videokártya | Stabil 60 FPS |
| Régebbi négymagos processzor, integrált grafika | Többnyire 60 FPS 1–2× supersamplinggel; 3×-nál a videokártya lehet a szűk keresztmetszet |
| Kétmagos vagy kis fogyasztású (Celeron, Atom) processzor | Nem tartja a 60 FPS-t. Ezt az alapjáték emulációja okozza, nem a Challenge |

Gyenge gépen ebben a sorrendben érdemes visszavenni: supersampling 3× → 1×, élsimítás ki, klasszikus pályák a remake helyett, TTT1-modellek ki.
A Challenge Mode kikapcsolása nem segítene: harc közben a HUD kb. 6 µs, a szabályellenőrzés ennél is egyszerűbb munka.

## Eredeti PS1

**Ez a program nem fut PS1-en.** PC-s kód, amely a lefordított játékba kapcsolódik. PS1-re újra kellene írni a játék lemezképébe épített módosításként. Az alábbi becslés arról szól, beleférne-e.

| Erőforrás | PS1 | A Challenge most | Beleférne? |
|---|---|---|---|
| Processzor | 33,9 MHz, képenként kb. 564 000 órajel, ennek nagy részét a Tekken 3 használja | Szabályok: néhány összehasonlítás képenként | A szabályok igen |
| Memória | 2 MB összesen, a játékkal közösen | kb. 47 KB kód, 32 KB adat, 2 MB munkaterület | Csak átírva: a munkaterület nagy része rekordhely és menükép, ezt néhány KB-ra kellene csökkenteni |
| Videomemória | 1 MB | Egy menükép 1,56 MB | A menü nem. A játék saját betűivel, kis csempékből újra kellene rajzolni |
| Mentés | Memóriakártya, 8 KB-os blokkok | 5 KB szöveg, növekszik | Igen, tömör formában egy blokkban |
| Lemez | 2× sebességű CD | HD skinek, TTT1-modellek, remake pályák | Nem. Csak a lemezen lévő harcosok, ruhák és pályák |

**Összegzés:** a 60 feletti szabály többsége, az idő, az érmek és a mentés átírva jó eséllyel elférne PS1-en is. A mostani menü, a HD képek, a vendég harcosok és a remake pályák nem. Azok a küldetések, amelyek nem PS1-es harcost vagy pályát kérnek, más ellenfelet kapnának.

## Ismétlés

```powershell
python workspace/perf-build.py
```

Utána egyszerre csak egy játék fusson: `WINDOW=1 MYSTAGES=1 PSX_FRAME_RING=1 PSX_GL_DRAW_TIMES=1 DBGDIR=<...>/dev/build/perf python workspace/check-retry.py <port> perf_menu` (illetve `perf_tournament`, `ROWS=1,2 … perf_fights`, `perf_where`), gyenge géphez `AFF=F000`. Kiértékelés: `workspace/perf-report.py <json>`.
