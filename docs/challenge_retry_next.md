# Challenge Mode – Retry és Next

Állapot: elkészült, 2026-12-24. A részletek a docs/handoffs/handoff_challenge_mode_p3_4.md fájlban vannak.

## Cél

Futam után ne kelljen végigmenni a főoldalon, a listán és a karakterválasztón. Az eredményképernyőről egy gombnyomással induljon újra a feladat, vagy a következő.

## Kezelés

Az eredményképernyő alján a mostani súgósor helyére három választás kerül:

    RETRY     NEXT     MENU

| Gomb | Hatás |
|---|---|
| Balra / jobbra | választás a három között |
| X vagy START | a kijelölt választás |
| Kör | mindig MENU, a Challenge főoldala, mint most |
| Fel / le | az eredménylista görgetése, mint most |

- Az alapkijelölés teljesítés után NEXT, vereség vagy elvétett cél után RETRY.
- Az első 30 képkockában a képernyő nem fogad gombot, így a harc végi gombnyomkodás nem indít új futamot.
- Ha nincs következő indítható feladat, a NEXT szürke és átugorható. Ilyenkor teljesítés után a MENU az alapkijelölés.

## Szabályok

**Retry**
- Ugyanaz a feladat, harcos, jelmez, moveset és oldal (P1 vagy P2).
- Gauntletnél az első meccstől indul, nulláról induló idővel és a feladat szerinti kezdő HP-val.
- A sorsolt ellenfelek ugyanazok maradnak, így ugyanazt a próbát ismétli. Új sorsolás a listából indítva jár.
- Az előző futam már el van mentve, a Retry új próbálkozásnak számít.

**Next**
- A kategórián belüli következő feladat. A hiányzó karakter miatt zárolt sorokat átlépi, az utolsó után nem ugrik át másik kategóriába.
- Mission, Gauntlet és Modifier alatt ugyanazzal a harcossal azonnal indul, új sorsolással.
- Canon Fights alatt a következő párharc oldalválasztója nyílik meg, mert ott a harcos is változik.

## Megvalósítás

### src/challenge/tmst_challenge.c és .h
- Új állapot: a kijelölt választás. A `challenge_finish` állítja be az alapértéket.
- `challenge_result_input(direction, confirm, back)`: mozgatja a kijelölést, és RETRY, NEXT, MENU vagy „még semmi” értéket ad vissza.
- `next_task()`: a következő indítható azonosító vagy -1, a meglévő `missing_for` alapján.
- `challenge_next()`: átállítja a `selection` értékét. Canon alatt a SIDES nézetet is beállítja, P1 oldallal.
- `challenge_draw`: eredménynél a három választás, a kijelölt arannyal.

### src/tournament/tmst_tournament.c
- A `tick` futamindító részéből közös `begin_run()` függvény lesz: `challenge_start`, ellenfél, `FLOW_BETWEEN`, `NEXT_MATCH`, a `STEP_SETTLE` lépés és a próbálkozásszámláló nullázása. Az első indítás, a Retry és a Next is ezt használja.
- A sorsolás után a `bracket` induló állapotáról másolat készül. A Retry ezt tölti vissza, a Next új `start_bracket` hívást kap.
- A `cover_input` SCR_END ága a `challenge_result_input` eredménye szerint indít, vagy a mostani módon visszalép.
- Az eredményképernyő alatt a játék már visszatölti a karakterválasztót. Ezért a Retry és a Next két esetet kezel: ha a rács már nyitva van, a nézetet VIEW_GRID-re állítja. Ha még nem, a meglévő NEXT_MATCH út teszi ezt meg a megnyitáskor.
- A harcost a `pick_tick` választja ki újra, ugyanúgy, mint a Gauntlet meccsei között.

A mentés formátuma, a feladatok azonosítói és a normál Tournament működése nem változik.

## Kockázatok

1. **Gombnyomás a rács betöltése előtt, közben és után.** Ez a legkényesebb rész, mindhárom időzítést külön kell próbálni.
2. **START nyomva tartva.** A Team Battle közvetlenül olvassa a START-ot, és véletlen csapatot sorsolhat. A meglévő elengedés-ellenőrzésnek a Retry és a Next alatt is működnie kell.
3. **P2 oldal.** Az irányítás átadásának a Retry után is a P2 harcosra kell állnia.
4. **AI-szint.** Gauntlet közbeni vereség után az első meccs szintjére kell visszaállnia.

## Ellenőrzés

**Automata, tests/c/challenge_main.c**
- alapkijelölés győzelem, vereség és elvétett cél után
- NEXT zárolt sor átlépésével és a kategória végén
- Retry után nulla idő, nulla megnyert meccs, helyes kezdő HP
- két egymás utáni futam két bejegyzést ad a mentésben
- az összes meglévő Challenge- és Tournament-teszt

**Játékban, debug builddel, külön mentéssel**
- Mission: vereség → Retry, győzelem → Next
- Gauntlet: vereség a 2. vagy 3. meccsen → Retry, azonos ellenfelek és helyes HP
- Canon: Retry P2 oldallal, Next az oldalválasztóra
- vendég- és DR-karakter, valamint nem alap moveset megtartása
- gyors, késői és nyomva tartott START
- MENU, Pause RESET, majd normál Tournament és Arcade

## Sorrend

1. Választás, kirajzolás és automata tesztek.
2. Retry, majd játékbeli próba.
3. Next és a Canon oldalválasztó, majd játékbeli próba.
4. Release build és handoff.

## Nem része

- Retry a szünet menüből. A Pause RESET továbbra is a Challenge főoldalára visz.
- Külön briefing képernyő.
- Küldetéslétra és feloldások.
