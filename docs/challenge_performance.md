# Challenge Mode – teljesítménymérés

## 2026-12-24: mérés a futó játékban

A képkockaidők, az akadások, a gyenge PC és a PS1: [challenge_how_it_runs.md](challenge_how_it_runs.md).

### Elkészült gyorsítások (2026-12-24)

| Változás | Eredmény |
|---|---|
| A menü háttere eltárolva, lépésenként csak másolat | Lista görgetése 1,96 → 1,36 ms, eredményeké 2,20 → 1,34 ms lépésenként (kis mérőprogram, bitre azonos kép) |
| Az üres rajzlista-elemek kihagyása, a textúra nélküli lapok gyorsabb átlépése | A játékban nem mérhető különbség |
| Az eredménykép portréja és érmei már a töltőképernyőn beolvasva | Az eredményképen 16,7 ms fölötti képek: 10 / 606 → 4 / 587 (kevés minta, lehet szórás) |

A KO utáni 70–90 ms-os akadás **javítva** (`src/core/tmst_camera.c`; 2-2 harcban 77,0 és 71,6 ms helyett legfeljebb 19,4 ms). Az ok: az alapjáték a kör végén, a győztes-póz beállításakor (`0x8003D1C0`, `0x8003D1C8`) mindkét harcost kirajzolja, majd ugyanabban a képkockában a rendes rajzolás (`0x8002BA64`) is.
  P1 árnyéka így kétszer kerül a rajzlistába, a lista körbeér, és a bejárása csak a korlátnál (200 000, illetve 262 144 elem) áll meg.
  Arcade, Team Battle és Survival módban is minden kör végi KO-nál megvan; Practice módban nincs.
  TMST nélküli, tiszta v1.6.5-ön is megvan (62–108 ms). Jelentés a fejlesztőnek: `docs/handoffs/upstream_ko_stall.md`.

A kis mérőprogram ideje a gép órajelétől függ: ugyanaz a kód aznap 1,96 és 4,26 ms-ot is adott görgetésre. Csak közvetlenül egymás után mért számokat érdemes összevetni.

**Kipróbálva és visszavonva:** a menükép feltöltésének sávokra bontása és csak a változott sorok feltöltése (`tmst_overlay.c`). Nem hozott mérhető hasznot. A „30 képenként hosszabb kép” csak a mérőszám hibája volt: megkevert képkockákon is ugyanakkora.

### További lehetőségek (nincs megcsinálva)

1. A KO utáni akadás javítása (**kész**): a `0x8003A818` burkolójában (`src/core/tmst_camera.c`) a kör végi két hívás idejére a játék saját „ne rajzolj" jelzője (`0x800ADCA4`) 1.
   A póz beállítása lefut, a rajzolás a rendes helyén történik. Próbában 2-2 harc: 77,0 és 71,6 ms helyett legfeljebb 19,4 ms.
2. Az Expanded pályaolvasója (`pack_far_mean`): az átlagszín egyszeri kiszámítása és eltárolása. Az Expanded kódja, ott kell jelezni.
3. Supersampling 3× → 2× gyengébb videokártyán.

### Aranyidők

Mintavétel: védekezés nélküli játékos, a CPU a küldetés valódi szintjén (1). Az idő a FIGHT-tól számít.

| Küldetés | Kért élet | Régi arany | Mikor jutott oda a játékos |
|---|---|---:|---|
| 34 BERSERKER HUNT (Kazuya) | legfeljebb 10% | 16 s | 11-ből 5 meccsen 16 s-on belül (12,8–15,4); kétszer sosem, mert a CPU átugrotta a sávot |
| 6 ON THE EDGE (King) | 20% alatt | 18 s | 8-ból 3 meccsen 18 s-on belül (15,2–17,4); egyszer sosem |
| 13 GREAT SISTER (Anna) | legfeljebb 5 HP | 21 s | 8-ból 3 meccsen (16,4–18,6), a többin kimaradt a sáv |
| 14 HALF BLOOD (Jin) | 50% alatt, saját sebzés előtt | 20 s | 5,9–13,0 s, utána 7–14 s marad a KO-ra |
| 28 FOSSIL FIGHT (Alex) | 25–50% | 18 s | 8,2–11,8 s |

Az új idők: 34: 24 / 32 / 40 s, 6: 26 / 36 / 45 s, 13: 26 / 36 / 50 s.

A mérés nem tartalmazza a 170 HP kiütését, ezért az első három a valóságban ennél is ritkább. A leggyorsabb mentett teljes meccs 5,75 s, így a 6 s-os aranyak sem lehetetlenek.

## Kék felület és HD karakterválasztó

A 2026. december 22-i Release adataival, 21 alapkarakterrel és 32 vendéggel futtatott 21 ismétlés mediánja és maximuma az alábbi táblázatban látható.

| Művelet | Medián | Maximum |
|---|---:|---:|
| Belépéstől az első menüképig | 3,86 ms | 5,33 ms |
| Feladatlista első képe | 2,19 ms | 3,64 ms |
| Lista görgetése lépésenként | 1,73 ms | 2,44 ms |
| Eredmények első képe | 2,31 ms | 5,33 ms |
| Eredmények görgetése lépésenként | 1,96 ms | 2,90 ms |
| Harci HUD hívásonként | 2,50 µs | 3,11 µs |

Az előzetes hét futásban az első eredménykép egyszer 18,29 ms-ot igényelt. A 21 ismétlésben ez nem fordult elő újra. Ha játék közben is akad az első eredménykép, érdemes külön mérni a portré beolvasását és a GPU-feltöltést. A mérőprogram a karakterválasztót, a GPU-t és a teljes játékhurkot nem méri. A görgetés és a HUD maximuma a futásonkénti átlagok legnagyobbika.

## Korábbi mérés a zöld felülettel

Hét külön folyamat mediánja Intel Core i5-13450HX gépen, Windows alatt, Clang -O3 fordítással. Az időbe a fájlolvasás is beleszámít. A fájlrendszer gyorsítótárát nem ürítettem. A helyi Release adatokat használtam 21 alapkarakterrel, 32 vendéggel és HD betűkkel. A menü üres mentéssel indul, az eredménylistán 21 tesztrekord van.

| Művelet | Előtte | Utána |
|---|---:|---:|
| Megnyitástól az első kész menüképig | 280,35 ms | 8,53 ms |
| Ebből a karakterkészlet előkészítése | 69,32 ms | 0,03 ms |
| Karakterképek képpontadata a nyitóoldalon | 9 176 704 bájt | 0 bájt |
| Feladatlista első rajzolása | 3,60 ms | 4,71 ms |
| Feladatlista görgetése, lépésenként | 4,25 ms | 3,93 ms |
| Eredmények első rajzolása | 4,01 ms | 5,47 ms |
| Eredmények görgetése, lépésenként | 4,73 ms | 4,53 ms |
| Harci HUD hívásonként | 9,33 µs | 5,73 µs |

A nyitóoldal tartománya 240,69–323,65 ms-ról 6,56–9,90 ms-ra változott. A lista és az eredmények első rajzolása drágább lett. Az első eredménynél 199 040 bájt karakterkép volt a memóriában. Az első eredmény leglassabb mintája 14,26 ms volt, így lassú háttértáron továbbra is lehet akadás. A két görgetési mérés futásonként 80 lépés átlaga, a HUD-é 6000 hívásé. A kis görgetési különbségek a mérések szórásán belül vannak.

A nyitóoldal, lista és eredmények vásznának ellenőrzőösszege végig 547145996, 2976114825 és 3832342227 volt. A teszt szimulálja a játék memóriáját és a VRAM-ot, kihagyja a teljes játékhurkot, GPU-feltöltést és megjelenítést. Az adatokból a teljes játék FPS-e és memóriaigénye nem határozható meg.

## Következő mérések gyengébb gépen

1. Rögzítsük külön a bemenettől az első megjelenített képig eltelt időt és a teljes képkockaidő 95. és 99. percentilisét. Mérjünk első indítást és ismételt belépést, 60 másodperc görgetést és egy teljes Gauntletet. 60 FPS mellett a teljes keret 16,67 ms.
2. Ha a portréváltás okozza a kiugrásokat, mérjük külön a lemezolvasást, dekódolást és GPU-feltöltést. Lassú lemezen próbáljuk ki, hogy a menü azonnal megjelenik, majd a kiválasztott portré külön érkezik. Gyors görgetésnél a már elhagyott sor kérelme eldobható.
3. Az egyszer már látott képek jelenleg a közös gyorsítótárban maradnak. Mérjük meg a memória csúcsát az összes karakter végiggörgetése után. Ha szükséges, csak a látható és néhány legutóbbi portrét tartsuk meg, a Tournament által használt képeket védve.
4. Ha a görgetés rajzolási költsége dominál, először a változatlan fejléc és háttér újrarajzolását vizsgáljuk. Egy teljes 854 × 480 képpontos ARGB másolat közel 1,56 MiB plusz memóriát kérne.

## Ismétlés

A TMST könyvtárból, kész Release adatokkal, PowerShellben futtatható. A mérés ideiglenes mentést használ.

~~~powershell
$env:CC=(Resolve-Path ../../.setup/tools/toolchain-1.0.10/bin/clang.exe).Path
python tests/bench_challenge.py 7
~~~

A kimenet oszlopai sorrendben a medián, minimum és maximum. A helyi nyers mérések a workspace/challenge-before.txt és workspace/challenge-after.txt fájlokban vannak. A jelenlegi mérőprogram az optimalizált változatot méri.

A logó vagy a medálok PNG-jének cseréjekor futtasd a `python tests/bench_challenge.py --pack` parancsot a Release fordítás előtt. Azonos fájlméretű PNG-cserét a játék nem észlel. Hiányzó vagy csonka csomagnál a PNG-t használja.
