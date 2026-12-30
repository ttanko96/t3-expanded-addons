# MODIFIERS: pályák és skinek (2026-12-27)

**Állapot: a felhasználó jóváhagyta, a kódban van (`src/challenge/tmst_challenge.c`).** Kuma, Ogre, Bruce, Baek és Devil az első ruháját kapta (T3 P1, illetve TTT P1).

A Missionökben és a Gauntletekben nem használt 14 pálya mind szerepel egyszer, a 38 skinből 35.
A `-` pálya azt jelenti, hogy marad a mostani viselkedés. 2026-12-28 óta az 1-25. pályája fix (máshol is szereplő pályák). A **félkövér** ellenfél új: ott most sorsolt az ellenfél.

| # | Modifier | Ellenfél és skin | Pálya |
|---|---|---|---|
| 1 | Glass Cannon | **Xiaoyu** TTT P2 | T3 Xiaoyu |
| 2 | No Repeats | **Lei** TTT P2 | T3 Lei |
| 3 | Slow Burn | **Michelle** TTT P3 | T1 Szechwan |
| 4 | Thick Fur | Kuma T3 P1 | T1 King George Island |
| 5 | Vampire | **Anna** T3 P1 | T2 Taj Mahal |
| 6 | Regenerator | Ogre T3 P1 | T3 Ogre |
| 7 | Blood Debt | **Kazuya** Legacy 1 | T1 Acropolis |
| 8 | Sudden Death | **Bryan** T3 P2 | T3 Paul |
| 9 | Mirror Damage | **Nina** TTT P2 | TTT Nina |
| 10 | Life Swap | **Lee** TTT P2 | TTT Law |
| 11 | Iron Body | Gun Jack T3 P2 | T3 Nina |
| 12 | Reverse Vampire | Heihachi TTT P2 | TTT Heihachi |
| 13 | Broken Arm | King Legacy 3 | T2 Church Sanctuary |
| 14 | Half A Fighter | Paul TTT P1 | T2 New York City |
| 15 | Backwards | Yoshimitsu TTT P2 | T1 Angkor Wat |
| 16 | Button Roulette | Xiaoyu TTT P1 | TTT Xiaoyu |
| 17 | Boxing Night | Bruce TTT P2 | T1 Stadium |
| 18 | Kick School | Baek TTT P1 | T3 Hwoarang |
| 19 | Fading Power | Heihachi T3 P1 | T3 Heihachi |
| 20 | Shift Change | Law T3 P3 | T2 Great Wall |
| 21 | Time Bomb | Anna TTT P1 | T2 Athens |
| 22 | Double Damage | King TTT P2 | T3 King |
| 23 | Berserker | Heihachi Legacy 2 | TTT Jin |
| 24 | Momentum | Eddy T3 P2 | TTT Eddy |
| 25 | Risk And Reward | Hwoarang T3 P2 | T3 Hwoarang |
| 26 | Right Hand | **Ganryu** TTT P1 | T1 Fiji |
| 27 | Heavy Kicks | Law T3 P2 | T3 Law |
| 28 | Death Wish (volt Orthodox) | **King** T3 P1 | TTT Paul |
| 29 | No Backstep | **Gon** T3 P2 | T3 Gon |
| 30 | Low Ceiling | **Panda** TTT P1 | T2 The Great Wall |
| 31 | Standing Room | **Julia** TTT P2 | T3 Heihachi |
| 32 | Chaos Battle | **Mokujin** TTT P1 | T2 Cambodian Wetlands |
| 33 | Button Thief (volt Time Thief) | **Kunimitsu** TTT P2 | T3 Yoshimitsu |
| 34 | Time Penalty | Jin T3 P3 | T3 School |
| 35 | Blood Price | **Armor King** TTT P1 | T1 Acropolis |
| 36 | Nightmare | Devil TTT P2 | TTT Unknown |
| 37 | War Machine | Gun Jack TTT P2 | TTT Eddy-A |
| 38 | The Immortal | True Ogre TTT P1 | T3 Ogre |
| 39 | Power Outage | **Law** TTT P1 | T3 Lei |
| 40 | Final Curse | **Unknown** TTT P2 | TTT Unknown |

**2026-12-28: a 26-40 a felhasználó által jóváhagyott új lista (skinek, pályák, szabályok), mind a 40-nek fix pályája van.**
Minden rendes skin, karakter és pálya szerepel legalább egyszer a Challenge módban; csak a 7 EXTRA skin nem (a kód azokat nem tudja az ellenfélre adni).

## A 26-40 szabályai (2026-12-28)
| # | Szabály | Arany / ezüst / bronz | HUD |
|---|---|---|---|
| 26 | Csak RP. | 10 / 19 / 34 | |
| 27 | Csak RK. | 12 / 21 / 36 | |
| 28 | **Új:** fél HP fölött fele, 25% alatt dupla sebzés (a dupla 1 HP-ig visz, az utolsó találat a játékosé). | 24 / 32 / 40 | HALF, DOUBLE |
| 29 | Csak a hátra irány letiltva (a felhasználó kérésére; a bal-jobb tiltás Gon ellen túl nehéz volt). Az ellenféltől számít: a harcos `+0xC6` bájtja (0: bal oldalon áll, 1: jobbon) dönti el, oldalcserénél vált. Előre, fel, le szabad; hátra tartva nem lehet védeni. | 17 / 26 / 40 | |
| 30 | Fel irány letiltva (a javasolt Jet Lag a felhasználó döntésére kimaradt). | 9 / 18 / 33 | |
| 31 | Le irány letiltva. | 8 / 17 / 32 | |
| 32 | **Új:** 4 mp-enként bal végtagok, rúgások, fordított irányok, jobb végtagok, ütések, mindig ebben a sorrendben. | 15 / 25 / 40 | LEFT, KICK, REVERSE, RIGHT, PUNCH |
| 33 | **Új (BUTTON THIEF):** minden kapott találat ellop egy támadógombot (LP, RP, LK sorrendben, RK mindig marad), minden bevitt találat egyet visszaad. A vállgombok letiltva. | 12 / 22 / 36 | NO LP, KICKS, ONLY RK |
| 34 | 30 mp, minden kapott találat -3 mp, a játék fenti nagy számlálóján (`CLOCK` 0x800ADBCC, minden képkockán a hátralévő idő). Végtelen köridőnél (0x800954B0) lent LEFT n. | 13 / 20 / 28 | -3 SEC (1 mp-ig a találat után) |
| 35 | **Új:** minden támadógomb-nyomás 2 HP, találat nélkül is, 1 HP-ig (FIGHT előtt ingyen, a vállgombok letiltva, az egyszerre nyomott gombok egynek számítanak). | 14 / 23 / 38 | |
| 36 | **Új (harmadik változat):** 3 mp világos, 3 mp sötétség: 0,75 mp alatt elsötétül, 1,5 mp teljesen fekete, 0,75 mp alatt kivilágosodik (`challenge_darkness()`, rajz: `darkness()` a tournamentben). Az egész képernyőre: az életcsíkokra, a nevekre, az órákra és az érmekre is; szünetben és KO után nincs. Teljes HP-ról. | 9 / 18 / 33 | |
| 37 | **Új (HP-határ helyett):** Gun Jack motorja éget: 1700 egységen belül -10 HP/mp, 1 HP-ig (összeérve kb. 950, a kör elején 2100 a távolság; `near_engine()`). | 10 / 19 / 34 | HOT |
| 38 | **Új:** az első KO nem számít, teljes HP-val feláll (volt fél; `challenge_ko_missed()`). | 16 / 25 / 40 | LIVES 2, LIVES 1 |
| 39 | 3 mp támadás, 3 mp tiltás (volt 3 + 2). | 16 / 25 / 40 | WAIT |
| 40 | **Új:** MEDIUM CPU (a HARD-nál eggyel könnyebb), 9-es AI-szint, teljes HP-ról, -5 HP/mp 1 HP-ig; minden találat 2 mp-re megállítja. | 16 / 25 / 40 | CURSE, SAFE |

Az idők a felhasználó Kazuya-köreiből (2026-12-29), csak a mostani szabállyal játszott körökből; a 21-25 ideje is: 21: 12 / 20 / 32, 22: 11 / 21 / 36, 23: 15 / 23 / 36, 24: 12 / 21 / 36, 25: 11 / 20 / 35.
Játékbeli próba: `workspace/gauntlet-tools/modlast.py` (ROWS, DBGDIR, OUTDIR, LIVES). Teszt: `check_last_modifiers()`.

## Következmények
- 30 Modifier sorsolt ellenfele most fix: minden körben ugyanaz a harcos jön.
- A célszövegek és az éremidők nem változnak; az időket játék után érdemes újramérni.
- A meglévő Modifier-rekordok megmaradnak, de más ellenfél ellen születtek.
- True Ogre harcában a háttér mindig fekete; a 38. a T3 Ogre pályát kapja, mint a többi True Ogre-harc.
