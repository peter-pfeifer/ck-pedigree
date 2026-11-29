# Formát dat projektu

Všechna data jsou v `data/`. Web se z nich generuje (`npm run data`), nikdy needituj `web/src/data/site.json` ručně.
Po změnách spusť `python3 -I tools/kontrola.py` a `python3 -I tools/kontrola_plus.py` (viz Kontroly dát na konci).
Ukázku vyplněných dat má `SKILL_DIR/template/ukazka/`.
Položky do JSON souborů přidávej a měň přes `python3 -I tools/zapis.py` (zachová formát souboru, viz SKILL.md).

## `osoby.py` – předci
Kekulého čísla: 1 = výchozí osoba, otec osoby n = 2n, matka = 2n+1.
| číslo | kdo |
|---|---|
| 1 | výchozí osoba (u ženy `sex="F"`) |
| 2, 3 | otec, matka |
| 4–7 | prarodiče (4, 5 otcovi rodiče; 6, 7 matčini) |
| 8–15 | pradědečci a prababičky = **8 rodů** (`LINES`) |
| 16–31, 32–63 … | každá další generace dvojnásobek |

Otec předka 22 je 44, matka 45; dítě předka 45 je 22 (45 // 2). Muži mají sudá čísla.

```python
P = {
 8: dict(n="Jan Novák", y="1890–1944", st="doc",
         f=["* 14. 2. 1890 Holice čp. 112", "kovář", "× 20. 6. 1919 Holice Josefa Pokorná", "† 1944 Holice"],
         r=["holice_krest_jan_novak_1890", "holice_snatek_jan_novak_josefa_pokorna_1919"],
         note="Proč nejistota / rozpor / odkud údaj"),
 9: dict(n="Josefa Pokorná", y="* 1895", st="doc", f=[...], r=[...]),
 33: dict(n="otec neuveden", st="unk", f=[], note="Nemanželský syn; otec v matrice není."),
}
```
- `n` jméno (ženy rodným příjmením), `y` roky pro přehledy (`"* 1895"`, `"1890–1944"`, `"asi 1720–1785"`, `"1680 – před 1740"`,
  `"† 1940"` když známe jen úmrtí; nic nevíme → `""`).
- `f` fakta: začínají `*` (narození), `×` (sňatek), `†` (úmrtí) nebo jsou volný text (řemeslo, bydliště).
  Názvy obcí ve faktech používá mapa (`mista.json` → `re`).
  Sňatek jmenuje partnera (`× 1919 Holice Josefa Pokorná`); `kontrola.py` hlásí, když žádný sňatek nejmenuje osobu
  na sousedním čísle (manžel 2k, manželka 2k+1, i přes `SAME`). U `doc` hlásí `čp.`, které není v žádném citovaném
  zápisu (`shrnuti`, přepis) jako číslo domu (`čp. 23`, `No 23`, `N. 23`, `[Dům] 23`, `z Ostřetína 23`; datum, věk ani
  číslo zápisu, strany či snímku neplatí); číslo převzaté odjinud označ ve faktu zdrojem: `* 1862 Ostřetín čp. 23 (podle stromu)`.
- `ged`, `uid` – ID osoby v původním stromu (GEDCOM z MyHeritage…) a jeho `_UID`; doplňuje `ged_import.py`
  (`--osoby`, `--ged-id`) nebo `zapis.py ged`, ručně je neměň.
- `r` klíče zápisů ze `zaznamy.json`; přidávej je `python3 -I tools/zapis.py odkaz <číslo> <klíč> [<klíč> …]` (u `SIDE`
  místo čísla část jména) – nástroj zachová zbytek souboru a ověří, že zápis existuje. `st` viz `matriky.md`: `doc` přečteno v matrice, `prob` pravděpodobné,
  `fam` od rodiny (i strom, který si rodina vede sama, např. GEDCOM z jejího MyHeritage), `mh` cizí strom z internetu, `unk`.
- **Pre web (ck-pedigree):** `souhrn="…"` – krátky text pre rodinu (2–5 viet: kto to bol, kde žil, čo je zaujímavé);
  na stránke osoby je hore namiesto poznámky, poznámka ide do „Podrobnosti ze zápisů“. Pri nových zisteniach ho aktualizuj.
  `cz="…"` – česká podoba mena, keď je `n` v tvare zo zápisu (latinsky, nemecky: `n="Matthaeus Novack"`, `cz="Matouš
  Novák"`); `varianty=[…]` – ďalšie tvary mena v zápisoch (web ich ukáže, hľadanie a kontroly ich poznajú).
  `hore=["* 1850 Holice", "† 1900 Holice"]` – ručná oprava hornej časti stránky (inak ju vyberie `tools/vitalne.py`).
  `note` môže byť aj zoznam oddielov `[("Pôvod", "text"), ("Otvorené otázky", ["odrážka", "odrážka"])]`.
- `istota=dict(krest=…, narozeni=…, snatek=…, umrti=…, otec=…, matka=…)` – nepovinné (ck-pedigree): istota **jednotlivých**
  údajov tými istými hodnotami ako `st`. `st` hovorí o osobe ako celku, `istota` o tom, čo presne je doložené – napr.
  krst doc, ale otec len prob. `otec`/`matka` = istota väzby dieťa → rodič (číta ju `kontrola_plus.py` a `uloha.py`).
  Doložený údaj neprenášaj na celú vetvu: doložený praprarodič za neistým spojením je stále neistý predok.
- `LINES = {8: ("Novákové", "Kováři z Holic…"), …}` – jen čísla 8–15; název rodu = příjmení v množném čísle. Vyplň hned, jak znáš pradědečka nebo prababičku – bez LINES web neukáže rody a nepřijde rada k příběhu.
- `SIDE` – sourozenci a další příbuzní: `dict(k=<číslo předka>, n="Josef Novák (1865–1920)", t="text", r=[klíče])`.
  Nepovinne `id="s_marta"` (odkaz z `RODINY`), `sex="M"` alebo `"F"` (pohlavie v GEDCOM; inak sa odhadne z textu „syn/dcera/bratr/sestra“, alebo `U`),
  `cz`, `varianty` ako pri osobe (alternatívne mená v GEDCOM). Na webe sa `id` a `sex` neukazujú.
- `RODINY` – (nepovinné, ck-pedigree) rodiny, ktoré z čísel osôb nevyplynú; len pre export do GEDCOM:
  `RODINY = [dict(husb=2, wife="s_marta", deti=["s_lida", "s_hana"]), dict(husb=1, wife="s_vera", deti=[], rozvod=True, misto="Holice")]`.
  `husb`, `wife` a `deti` sú čísla osôb z `P` alebo `id` zo `SIDE`; `rozvod=True` pridá rozvod (`DIV`), `misto` je miesto sobáša.
  Rodina s dvojicou, ktorá už rodinu má (napr. 2 × 3), sa nezdvojí, len sa do nej doplnia deti. `kontrola.py` hlási chybou
  neznáme číslo osoby, neznáme `id` a duplicitné `id` v `SIDE`, `sex` mimo M/F upozorní.
- `ISSUES` – dvojice `("Otázka", "Vyřešeno: … / Hypotéza: … / Otevřené: …")` → stránka „Co hledáme“ (vyřešené se skryjí).
  Jde na web – nepiš sem citlivé věci (příčiny úmrtí, rodinné spory) bez souhlasu.
- `HYPOTEZY` – `dict(rod=8, nadpis="…", text="…", polozky=[("jméno", "text")], zaznamy=[klíče])` → stránka rodu.
- `SAME = {350: 140}` – předek, který je v rodokmenu dvakrát (alias → hlavní číslo; alias v `P` může mít `f=["TÁŽ OSOBA jako 140"]`).

## `zaznamy.json` – zápisy
```json
[{"klic": "holice_krest_jan_novak_1890", "svazek": "1a0b2337", "snimek": 57, "druh": "N",
  "datum": "14. 2. 1890", "nazev": "Křest Jana Nováka",
  "shrnuti": "Jan, syn Václava Nováka, kováře v Holicích čp. 112, a Barbory roz. Malé z Ostřetína.",
  "odkaz": "https://aron.vychodoceskearchivy.cz/apu/…/dao/…/file/…"}]
```
- `klic`: malá písmena bez diakritiky, `obec_druh_kdo_rok` (druh: krest, snatek, umrti, index, scitani…). Je to i název obrázku.
- `druh`: N, O, Z, I (index/rejstřík), S (sčítání), J (jiný pramen).
- `datum` jako v češtině („14. 2. 1890“, „3/1867“, „1797“) – web podle něj řadí.
- nepovinné (ck-pedigree) `strana` (strana / fólio, napr. „s. 52“) a `ucastnici` (osoby a roly v zápise) – pozri
  „Účastníci zápisov a prípady kandidátov“ na konci; na web ani do GEDCOM-u nejdú.

## `svazky.json`
`{"1a0b2337": {"archiv": "SOA Zámrsk – Sbírka matrik…", "portal": "ARON", "svazek": "N Holice 1880–1900, sign. …",
"popis": "obce", "url": "odkaz na svazek"}}` – u ARON zapisuje `aron_img.py <apu> svazek`.

## `prepisy.json`
`{"<klic>": {"orig": "[Datum] 14. února 1890\n[Dům] 112\n[Otec] …", "cs": "Český překlad celou větou…"}}`
- `orig` věrný přepis po sloupcích, `[Název sloupce]` v hranatých závorkách, nejisté „(?)“, nečitelné „[…]“, zkratky ponechat.
- `cs` srozumitelný překlad pro rodinu; vysvětli staré pojmy (domkář, podruh).

## `zvyrazneni.json`
`{"<klic>": {"boxes": [[x0, y0, x1, y1]], "status": "ok", "note": ""}}` – zlomky šířky/výšky obrázku `vyrezy/<klic>.jpg`.
Zapisuje `ramecek.py`. Rámeček má obepnout celý čtený zápis (ne jen jméno).

## `mista.json`
`{"Holice": {"re": "Holic", "dotaz": "Holice, Česko", "lat": 50.066, "lon": 15.986}}` – `re` je regulární výraz hledaný
ve faktech osob (kmen slova, aby sedělo skloňování: „Holic“ najde Holice i v Holicích). Spravuje `mista.py`.
Pozor na kolize (Hradec Králové × Nový Hradec Králové – použij `(?<!Nový )Hradec`; krátká jména jako `\bBuku?\b`).
Hypotéza: `"hypoteza": true, "rod": 8`. Když OpenStreetMap obec nenajde („Žár“, malé osady), zkus třetí parametr – dotaz: `mista.py pridej "Žár" "Žár" "Žár, Zdíkov, okres Prachatice"`
nebo dotaz s větší obcí či okresem. U **víceznačných názvů** (Podolí, Dub, Lhota) vezme OpenStreetMap kteroukoli ves
(„Podolí, Česko“ = Podolí u Brna) – v posledním sloupci výpisu zkontroluj okres a dej dotaz se sousední obcí
(`mista.py pridej "Podolí" "Podol" "Podolí, Odlochovice"`). Místopis nejlíp zná rodina – když si nejsi jistý, zeptej se.
`mista.py` hledá jen sídla a pod seznamem upozorní, když našel něco jiného než obec (bar, ulici) nebo když je nový bod
víc než 50 km od všech ostatních míst projektu (nejspíš jiná obec stejného jména). Kontrola mapy (`kontrola.py`) u
předků bez obce vypíše v hranatých závorkách slova z faktů, která vypadají jako obec. Když je obec v `mista.json`,
jen ji výraz `re` nechytí ve skloňovaném tvaru („v Přesece“ × `Přesek`) – uprav výraz (`Přese?[kc]`).

## `dokumenty.json` – rodinné fotky a dokumenty na webu
`[{"img": "foto_svatba_1919", "popis": "Svatba Jana a Josefy, Holice 1919.", "osoby": [8, 9]}]` – `popis` je na webu
vidět jako popisek, vyplň ho (stejně jako `t` u bočních příbuzných).
Obrázek ulož přes `vyrez.py dokumenty/<sken>.jpg foto_svatba_1919` (vznikne `vyrezy/` i `zdroje/`).

## `web.json` – nastavení webu
Viz `web.md`.

## Markdown poznámky
- `research_log.md` – tabulka `| # | datum | zdroj | rozsah | hledáno | výsledek | citace |`, nové řádky na konec, i negativní.
  Web ji zobrazuje jako „Výzkumný deník“.
- `zajimavosti.md` – `## Nadpis` + text, odkazy `[Jméno](/osoba/<slug>/)`.
- `pribeh.md` – „Příběh <hlavního rodu>“: frontmatter `title`, `lead` + kapitoly `##`; když soubor neexistuje,
  položka menu se skryje. Jak psát: `pribehy.md`.
- Poznámky pro Clauda v markdownu piš jako `<!-- … -->` – na web nejdou.
- `archivni_dotazy.md`, `udaje_od_rodiny.md` – volný text.

## Odkazy na osoby (slug)
Slug = jméno bez diakritiky + rok, např. `jan-novak-1890`; při kolizi přidá číslo osoby. Přesné slugy po `npm run data`
v `web/src/data/site.json` (`people`). Při přejmenování osoby se slug změní – oprav odkazy v textech.

## Import rodinného stromu (Fáze 1)
- **GEDCOM** (`.ged`, export z MyHeritage/Geni/FamilySearch): `python3 -I tools/ged_import.py dokumenty/strom.ged "Jméno Příjmení"`
  vypíše předky s čísly, všechny události a poznámky a **frontu zápisů** (nejmladší známá událost u každého předka,
  a jestli už je v archivu). `--osoby` dá kostru pro `osoby.py`. Poznámky ve stromu bývají plné rodinných historek –
  přečti je a vytěž do `udaje_od_rodiny.md`.
- **Vazba na původní strom** (pro pozdější sloučení s MyHeritage): kostra z `--osoby` má u každé osoby `ged="@I…@"`
  (ID ve stromu) a `uid` (`_UID`) – **nemaž je**, ani při úpravách osoby. Původní `.ged` nech v `dokumenty/` a do
  `data/STAV.md` zapiš jeho název a datum stažení. Projekt, který strom importoval dřív (bez `ged`):
  `python3 -I tools/ged_import.py dokumenty/strom.ged "Výchozí osoba" --ged-id` – stejné číslo = stejná osoba, nástroj
  ověří jméno (i příjmení po sňatku z „provd.“) a rok narození (±1). Shody zapiš přidáním `--zapsat`; neshody ukaž
  uživateli (jiná osoba ve stromu, nebo jen jiný pravopis?) a potvrzené zapiš `python3 -I tools/zapis.py ged <číslo> <@I…@> [<uid>]`.
  Nově zjištění předci `ged` nemají – to je v pořádku, při sloučení budou nové osoby (`kontrola.py` je vypíše jako informaci).
- Starší strom z **Brother's Keeper** (kódování ANSI a česká data „SRPEN 1945“ nástroj převede sám): místa tam bývají
  v 6. pádě („Táboře“) – do `osoby.py` je přepiš do 1. pádu. Kořenem takového stromu často nejsou uživatel, ale jeho
  děti (oba rody) – výchozí osobu proto vyber jménem.
- **Záloha stromu z MyHeritage** (ZIP se souborem `<strom>.ftb` a složkou `Photos/` – databáze, ne GEDCOM): rozbal do
  vlastní složky v `dokumenty/` (bývá velká – dej ji do `.gitignore`), pak
  `python3 -I tools/ftb_export.py <strom.ftb> dokumenty/strom.ged "Jméno Příjmení" <rok narození> pracovni/prima_linie.md <složka Photos>`.
  Vznikne GEDCOM pro `ged_import.py` (bez adres, e-mailů a telefonů) a přehled přímé linie s **původem údajů** – u každé
  osoby, ze kterých cizích stromů (Smart Match) či zdrojů její údaje přišly. Osoba bez cizí citace = `fam`, doložená jen
  cizími stromy = `mh`. V přehledu jsou i připojené skeny (opisy matrik, parte, domovské listy) – přečti je, bývají to
  nejcennější rodinné doklady.
- Údaje ze stromů (i Smart Match) jsou jen vodítko k zápisu – datum a číslo domu tě dovedou na stránku, ale **jména vždy
  ověř v zápisu** (skutečná chyba: „sňatek“ ze Smart Match byl jiný pár ze stejného domu).

## Export do GEDCOM
`python3 -I tools/ged_export.py` → `pracovni/rodokmen.zip`: `rodokmen.ged` (GEDCOM 5.5.1, UTF-8) a složka `media/`
s výřezy zápisů, rodinnými fotkami a portréty (dokument s „portrét“ v názvu a jednou osobou je její hlavní fotka). ZIP se **rozbalí** (`rodokmen.ged` a `media/` vedle sebe) a importuje
se `.ged` – obrázky si program načte podle relativních cest (Gramps ano, **Family Tree Builder ne**). **Pro import
rovnou použij `--slozka`**: nástroj zapíše rozbalenou složku `pracovni/rodokmen/` (s `--koren 3`
`pracovni/rodokmen_koren3/`), ZIP nevznikne a cesty k obrázkům jsou **absolutní** – Family Tree Builder je načte.
Složku před importem nepřesouvej (po přesunu export zopakuj). Výřez zápisu je v citaci u události a se `--slozka`
i přímo u osoby (FTB obrázky z citací zahodí – formulář citace pole pro obrázek nemá). Se `--slozka` je navíc
zdrojem jeden zápis (titul „zápis, svazek, snímek“, archiv svazku) s výřezem – FTB ho ukáže ve „Zdrojích fotografií“;
bez `--slozka` je zdrojem svazek. Soubor ve složce je UTF-8 s BOM a CRLF – bez BOM FTB špatně přečte cestu
s diakritikou a obrázky nenačte. Obrázky ve složce jsou v plném rozlišení ze `zdroje/` (jinak `vyrezy/`),
`--plne-rozliseni` je u `--slozka` zbytečné. Portrét je ve složce i osobní fotkou FTB (okénko osoby ve stromu):
dvojice `OBJE` s `_PRIM_CUTOUT`/`_CUTOUT`/`_PARENTRIN`, čísla fotek `MH:P500001…` a `RIN MH:I<číslo>` u osob; `_PHOTO_RIN` a `_FILESIZE` má každý obrázek (jinak je
FTB nenačte).
- **MyHeritage s obrázky:** jen přes desktopový **Family Tree Builder** (zdarma): export s `--slozka`, File → Import GEDCOM →
  `rodokmen.ged` z té složky (z ručně rozbaleného ZIPu FTB obrázky nenačte – „Failed to Load Image“) → nový projekt (nebo „Merge into project“), **FTB restartovat** (obrázky jsou vidět až po restartu), zkontrolovat fotky u osob, pak **Sync** – strom i obrázky
  se nahrají na web. Web MyHeritage přijímá jen `.ged` (ZIP odmítne) a obrázky z GEDCOM nenačte nikdy (soubor
  obsahuje jen odkazy na ně); nahrání jen `.ged` na web = strom bez obrázků, fotky pak jen ručně.
  Pro MyHeritage exportuj s **`--cp-v-miste`**: číslo popisné jde i do místa události („Holice čp. 112, okres …“),
  protože adresu (`ADDR`) u narození, sňatku a úmrtí MyHeritage nezobrazí (jeho vlastní stromy mají číslo domu
  v místě, např. „Obora č.21“). Každý dům je pak pro MyHeritage samostatné místo (rozpoznání místa a mapa ho
  mohou vynechat) – proto to není výchozí; bez volby je čp. jen v adrese (Gramps ji zobrazí).
- **Gramps:** importovat rozbalený `.ged`.
Volby: `--url`, `--ciste` (viz níže), `--bez-obrazku` (jen `pracovni/rodokmen.ged`), `--plne-rozliseni` (i výřezy ze `zdroje/`), `--vystup <soubor>`,
`--koren <číslo>` (jen tato osoba a její předci, např. `--koren 3` = maminčina strana jako samostatný strom; čísla osob
zůstanou, aliasy `SAME` z jiné větve se přiberou i s předky; výchozí soubor `pracovni/rodokmen_koren3.zip`).
Existující soubor nástroj nepřepíše (jen s `--prepsat`), do `web/` nezapíše a hlídá příponu (`.zip`, s `--bez-obrazku` `.ged`).
U `--slozka` nahradí `--prepsat` jen `rodokmen.ged` a `media/`; složku s jinými soubory nepřepíše nikdy.
- Rodiny se odvozují z čísel (otec 2k, matka 2k+1), aliasy `SAME` jsou jedna osoba, zástupní rodiče („otec neuveden“)
  se nevyváží. Fakta se převádějí na události: `*`, `×` (sňatek v rodině), `†`; datum do tvaru GEDCOM (`asi` → ABT,
  `před` → BEF, `po` → AFT, `mezi … a …` → BET), obec podle `mista.json` (název z OpenStreetMap a souřadnice),
  `čp.` do adresy, závorky do poznámky. Ostatní fakta jsou povolání nebo poznámka. `SIDE` → poznámka u osoby,
  stav `st` → kvalita citací a poznámka „Původ údajů“. `LINES`, `ISSUES` a `HYPOTEZY` se nevyvážejí.
- **Bočné príbuzní v rodinách:** `SIDE` sa z textu zaradí do rodiny („syn/dcera/dítě … (N)“ = dieťa osoby N, pri predkovi v rodine
  s partnerom N^1; „bratr/sestra/sourozenec … (N)“ = súrodenec osoby N) a v súbore je ako osoba; neistý vzťah („možná“, „kandidát“,
  „nevlastní“, „?“) sa nepripojí a ostane poznámkou pri osobe. Výslovne cez `RODINY` (pozri vyššie). Žijúci a nedávno zomretí
  sú chránení aj tu; s `--koren` idú rodiny z `RODINY` len tie, v ktorých je niekto z vybranej vetvy. S `--rozdil` sa
  bočné príbuzní do rodín nezaraďujú.
- **`--url`:** každý zápis z matriky je samostatný zdroj s odkazom na snímku: citácia má `PAGE` = adresa snímky (pole `odkaz`
  zápisu, inak `url` zväzku) a zdroj sa volá „<názov zápisu> — <adresa>“ – MyHeritage ukáže odkaz priamo v profile osoby.
  Bez voľby sa nič nemení.
- **`--ciste`:** čistý export – bez poznámok (`NOTE`), udalosti len s dátumom a miestom (a len keď ich poznáme), bez bočných
  príbuzných s neistým vzťahom (do súboru len tí, čo sú zaradení do rodiny). Ochrana žijúcich ostáva.
- **Alternatívne mená a poznámka:** `cz` a `varianty` (pri osobe aj v `SIDE`) → ďalší `NAME` s `TYPE aka`; prívlastok „starší / st. /
  mladší / ml.“ ide do `NSFX`, nie do priezviska. `note` po oddieloch sa do `NOTE` zapíše ako prostý text „Nadpis: text …“.
- **`ged_potomci.py`:** z hotového `.ged` vyberie osobu a všetkých jej potomkov (aj s manželmi a manželkami):
  `python3 -I tools/ged_potomci.py pracovni/rodokmen.ged 16 pracovni/potomci.ged` (číslo osoby alebo `@I16@`; `--bez-partnerov` = len
  pokrvní potomkovia). Vstup je `.ged` (export s `--bez-obrazku`, alebo `rodokmen.ged` zo zložky po `--slozka`); z rodín ostanú len tie,
  v ktorých je rodičom potomok, zdroje len tie, na ktoré sa vybrané osoby odvolávajú.
- Prameny: svazek = `SOUR` (archiv jako `REPO`), zápis = citace se snímkem, shrnutím, přepisem a výřezem. Zápis se cituje
  u události jen při shodě druhu a roku – křest syna v `r` otce není otcovo narození, ten se cituje u osoby.
- **Soukromí:** žijící (poznámka „Žijící…“, bez úmrtí a narození v posledních 100 letech) a zemřelí před méně než 30 lety
  zůstanou jen jako „Žijící osoba“, resp. „Chráněná osoba“ u zemřelých (vazby bez údajů, fotek a zápisů). U lidí z posledních ~100 let se vynechá poznámka
  a příčina úmrtí, boční příbuzní z té doby a dokumenty s chráněnou osobou také. Zápis, ve kterém je i chráněná osoba,
  jde bez obrázku a přepisu – souhrn ho vypíše ke kontrole. `udaje_od_rodiny.md` se nevyváží.
- **Před exportem se vždy zeptej, jestli má export obsahovat i žijící osoby** (a kam soubor půjde). Vysvětli rozdíl:
  bez nich jsou žijící a nedávno zemřelí jen „Žijící / Chráněná osoba“ (údaje si uživatel doplní ručně); s nimi (`--zijici`) jsou
  v souboru jejich jména, data, místa, poznámky i fotky. Nahráním do cizí služby (MyHeritage, Ancestry…) je dostane
  i ta služba – u vlastního stromu je MyHeritage ostatním skrývá, ale data u ní budou. Výchozí odpověď je „ne“;
  `--zijici` použij jen na výslovné „ano“ a připomeň souhlas dotčených (`soukromi.md`). Na web takový soubor nepatří.
  Když projekt leží ve složce synchronizované do cloudu (Google Disk, OneDrive, Dropbox), řekni, že soubor s žijícími
  dostane i ten cloud, a nabídni ho po nahrání smazat.
- Projdi s uživatelem souhrn na konci (chránění, vynechané, chybějící obrázky, data, která nešla převést) dřív, než
  soubor nahraje. Nahrání GEDCOM na web MyHeritage vytvoří **nový samostatný strom** (se stávajícím se nesloučí).

### Sloučení se stromem na MyHeritage (rozdílový export)
Když má uživatel vlastní strom na MyHeritage (stažený `dokumenty/strom.ged`) a chce do něj dostat, co skill zjistil,
**neposílej celý export** – vznikl by druhý strom nebo stovky duplicit. Postup:
Celé sloučení jde přes **Family Tree Builder** (FTB) synchronizovaný se stromem na MyHeritage – web MyHeritage
GEDCOM do existujícího stromu nesloučí a obrázky nenačte.
1. **Čerstvý GEDCOM z FTB:** uživatel ve FTB otevře synchronizovaný projekt (předtím Sync) → Soubor → Export GEDCOM
   → uloží do `dokumenty/` jako `strom_<datum>.ged` (ID a `_UID` jsou stejné jako v exportu z webu). Starší strom
   nezná osoby přidané mezitím (Smart Match) a vznikly by duplicity; nástroj na strom starší než týden upozorní.
   Vazba osob na strom (`ged` u osob, viz Import rodinného stromu): `ged_import.py dokumenty/strom.ged "Výchozí osoba"
   --ged-id --zapsat`; neshody projdi s uživatelem.
2. `python3 -I tools/ged_export.py --rozdil dokumenty/strom.ged --slozka --cp-v-miste` → `pracovni/rozdil/`
   (`rodokmen.ged` + `media/`) a **přehled `pracovni/rozdil_zmeny.md`**. V souboru jsou **nové osoby** (bez `ged`)
   a **kotvy** – osoby ze stromu, ke kterým se nové připojují (rodiče, dítě, partner); kotva má jméno (i `_MARNM`) a data
   převzatá ze stromu, aby ji FTB v Kontrole duplicit našel. Osoby ze stromu s novými zápisy a obrázky jsou jen
   v přehledu; s **`--se-zmenenymi`** jdou i do souboru (každá = jedno spojení navíc – nabídni podle počtu).
   Kotva má jméno a data ze stromu i u chráněné osoby – vrací jen to, co strom už má; z projektu u ní nic není.
3. **Projdi s uživatelem přehled před importem**, hlavně „POZOR“: nová osoba na místě, kde strom už někoho má
   (výzkum našel jiného předka → po importu rozhodnout ve FTB; tatáž osoba jinak zapsaná → `zapis.py ged <číslo> <@I…@>`
   a export zopakovat), a rozpory dat (strom × doložený zápis).
4. Uživatel ve FTB (předem Soubor → Záloha): Import GEDCOM → **Merge into project** do synchronizovaného projektu →
   restart FTB → spojit kotvy podle přehledu: přehled uvádí **dvojice ID** (importovaná osoba dostane ve FTB ID podle
   pořadí v souboru 1, 2, 3…, originál má ID ze stromu 500…). Nástroje → Kontrola duplicit se sníženou citlivostí
   (~40 %) najde většinu kotev (ověřeno 8 z 10) – spojovat jen dvojice z přehledu, ostatní nálezy ne (u nových osob
   s upozorněním „nespojujte“). Kotvy, které kontrola nenajde, spoj ručně (importovanou kotvu poznáš podle nových
   rodičů nebo dětí z přehledu, originál je nemá) → Sync.
   FTB při importu nic sám nespojí (ověřeno: ani podle `_UID`), spojení kotev je vždy ruční.
5. Po Sync znovu Export GEDCOM z FTB do `dokumenty/` (`strom_<datum>.ged`), znovu `--ged-id --zapsat` (nové osoby dostanou `ged`)
   a do `data/STAV.md` zapsat, který strom platí. Bez toho by se příště tvářily jako nové.

## Kontroly dát (ck-pedigree)
Po každej zmene dát dva nástroje, oba len čítajú:

**`tools/kontrola.py`** – formát a väzby (chýbajúce polia, zväzky, prepisy, odkazy na zápisy, čísla domov, mapa,
citlivé údaje na webe…). Chýbajúce **výrezy** vypíše súhrnne podľa archívu s radou, ako výrez urobiť (MZA,
FamilySearch, ZA Opava, SOA Třeboň – zo snímky obrazovky v prehliadači; eBadatelna – `tools/ebadatelna.py`); zápisy,
pri ktorých výrez ide urobiť hneď nástrojom (ARON, Porta fontium, Matricula, iné), vypíše menami. Chýbajúce rámčeky
počtom. `--obrazky` vypíše všetko po zápisoch. Poznámka osoby môže byť text alebo zoznam oddielov
`[(nadpis, text | [odrážky]), …]` – kontrola číta oboje.

**`tools/kontrola_plus.py`** – obsahová kontrola; chyby (kód 1) oprav, upozornenia preveď:
| Čo hlási | Prečo |
|---|---|
| **CHYBA** osoba N je v `osoby.py` dvakrát | Python druhý záznam ticho prepíše – prvý by sa stratil |
| text „otec/matka X (N)“, ale N nie je v strome rodič ani dieťa osoby; „otec“ s nepárnym číslom | preklep v čísle, alebo osoba na zlom mieste vo vetve |
| rodič mal pri narodení dieťaťa menej ako ~14 r., matka viac ako ~52, otec viac ako ~75; rodič mŕtvy pred narodením; vek nad 105; **CHYBA** úmrtie pred narodením | zlé ztotožnenie alebo preklep v roku (pri „asi“ a „?“ väčšia tolerancia) |
| „sňatek nenalezen / sobáš nenájdený“, hoci osoba aj manžel(ka) citujú zápis sobáša | zastaraná poznámka – opraviť text |
| súhrn „N doložených osôb je oddelených neistým spojením“ (`--vsetko` = zoznam) | doložená osoba za neistým spojením rodič – dieťa: istota vetvy je len taká, ako jej najslabší článok |

Sila spojenia dieťa → rodič: pole `istota` dieťaťa – `istota=dict(otec="doc", matka="prob")` (hodnoty `doc`, `prob`,
`fam`, `mh`, `unk`; ďalšie kľúče ako `narozeni`, `snatek`, `umrti` slúžia na poznámku o istote jednotlivých údajov).
Bez poľa `istota` sa berie stav `st` rodiča; údaj rodiny (`fam`) pri rodičoch a starých rodičoch (čísla do 15) platí
ako spoľahlivý. Odpojené vetvy (chýbajúce dieťa) hlási `kontrola.py`.

## Účastníci zápisov a prípady kandidátov (ck-pedigree)
Pre spornú totožnosť, ktorú rozhoduje viac zápisov (menovci, dve rodiny jedného priezviska, kmotri a domy). Nič z toho
nie je povinné – projekt bez prípadov a účastníkov funguje ako doteraz. Na web ani do GEDCOM-u nejde nič z toho.
Pravidlá použitia: `reference/metodika.md` → Prípady kandidátov.

**Účastníci zápisu** – nepovinné pole `ucastnici` v `zaznamy.json`, jedna položka = jedna osoba v jednej roli:
```json
"ucastnici": [
 {"id": "u1", "rola": "dieta", "meno": "Joannes", "citanie": "iste"},
 {"id": "u2", "rola": "otec", "meno": "Wenceslaus Nowak", "citanie": "iste", "obec": "Holice", "dom": "12",
  "povolanie": "faber", "citacia": "pater Wenceslaus Nowak faber"},
 {"id": "u3", "rola": "matka", "meno": "Anna", "citanie": "iste"},
 {"id": "u4", "rola": "kmotor", "meno": "Josephus Nowak (?)", "citanie": "neiste"},
 {"id": "u5", "rola": "kmotra", "meno": "Ursula", "citanie": "iste",
  "vztah": {"k": "u4", "opis": "matka", "citacia": "cum matre sua Ursula"}}],
"strana": "s. 52"
```
- `rola`: `dieta`, `otec`, `matka`, `zenich`, `nevesta`, `otec_zenicha`, `matka_zenicha`, `otec_nevesty`,
  `matka_nevesty`, `kmotor`, `kmotra`, `svedok`, `zomrely`, `manzel`, `manzelka`, `ina` (pri `ina` povinný `opis`,
  napr. kupujúci, predávajúci, dedič – zmluvy, testamenty, pozemkové knihy).
- `meno` v tvare zo zdroja (aj s pádom, napr. „Adami“ = Adamov), neisté čítanie „(?)“, nečitateľné „[nečitateľné]“ –
  nič nedopĺňaj. `citanie` je istota **čítania** (`iste` / `neiste`), nie istota totožnosti.
- `vztah` – príbuzenstvo, ktoré rola nevystihuje; `k` je ID účastníka, **ku ktorému** sa viaže („so svojou matkou
  Uršulou“ = matka kmotra u4, nie dieťaťa ani jeho rodičov). Nepovinné `obec`, `dom`, `povolanie`, `citacia`.
- `strana` – strana alebo fólio zvlášť od `snimek` (číslo v prehliadači) a `odkaz` (číslo v URL sa môže líšiť).
- Zápis: `python3 -I tools/pripad.py ucastnici <kľúč> pracovni/x.json` (zoznam účastníkov, alebo
  `{"ucastnici": […], "strana": "…"}`). ID už zapísaných účastníkov ostávajú; pri inom obsahu toho istého ID nástroj nič
  nezmení a vypíše rozdiel (`--prepis` = prepísať). `zapis.py --sloucit` na to nepoužívaj – nahradí zoznam celý.

**Prípad** – `data/pripady/<id>.json` ku karte v `data/kandidati.md`, ktorá má riadok `- **Prípad:** <id>`:
```json
{"id": "holice-novak-8", "karta": "K1", "osoba": 8,
 "varianty": [["Novák", "Nowak", "Nowack"], ["Josef", "Joseph", "Josephus"]],
 "kandidati": [
  {"id": "josef-1820", "nazov": "Josef Novák * 1820, kováč v Holiciach č. 12", "osoba": 16},
  {"id": "josef-1818", "nazov": "Josef Novák * 1818 Ostřetín", "vylucene": "#31 – zomrel ako dieťa"},
  {"id": "vaclav", "nazov": "Václav Novák, kováč v Holiciach č. 12", "typ": "suvisiaca"}],
 "vyskyty": [
  {"zapis": "holice_snatek_josef_novak_1849", "ucastnik": "u1", "stav": "potvrdeny", "kandidati": ["josef-1820"],
   "dovod": "ženích z č. 12, kováč", "doklad": "#12"},
  {"zapis": "holice_krest_jan_novak_1890", "ucastnik": "u4", "stav": "mozny", "kandidati": ["josef-1820"],
   "dovod": "kmotor – len meno, čítanie neisté"},
  {"zapis": "holice_krest_jan_novak_1890", "ucastnik": "u2", "stav": "potvrdeny", "kandidati": ["vaclav"],
   "dovod": "otec dieťaťa, kováč z č. 12", "doklad": "#40"},
  {"pracovny": "w1", "ucastnik": "p1", "stav": "nepriradeny", "dovod": "iný dom – overiť"}],
 "pracovne": [
  {"id": "w1", "druh": "N", "datum": "3. 5. 1852", "svazek": "1a0b2337", "snimek": 61, "strana": "s. 120",
   "odkaz": "https://…/file/…", "obec": "Holice", "zdroj": "poznámky z čítania, #40",
   "ucastnici": [{"id": "p1", "rola": "otec", "meno": "Josephus Nowak", "citanie": "neiste", "dom": "45"}]}],
 "pokrytie": [
  {"svazek": "1a0b2337", "snimky": "40-80", "stlpce": ["kmotri"], "popis": "krsty 1845–1855", "dennik": [40]},
  {"svazek": "4c5d6e7f", "popis": "register sobášov (rozsah snímok neznámy)"}]}
```
- `kandidati` – kandidáti otázky (`typ` `kandidat`, predvolené) a súvisiace osoby (`suvisiaca` – súrodenec, rodič,
  ktorých výskyty pomáhajú rozlíšiť). Vylúčený kandidát ostáva s odkazom na dôvod (`vylucene`); záver a argumenty sú
  v karte. `osoba` (číslo z `P`) slúži len na zobrazenie – nič neprepája.
- `vyskyty` – priradenie jedného účastníka (zápis alebo pracovný výskyt + ID účastníka): `nepriradeny` (bez kandidáta),
  `mozny` (jeden alebo viac kandidátov – nie je doklad), `potvrdeny` (práve jeden kandidát + `dovod` + `doklad`).
- `pracovne` – výskyt, ktorý ešte nie je v `zaznamy.json` (napr. z poznámok dlhého behu): vlastné `id`, `druh`, `datum`,
  `svazek`, `snimek` (**číslo v prehliadači**, číslo z URL patrí do `odkaz`), `strana` alebo `poradie` na snímke (dva
  zápisy na jednej snímke sa inak nerozlíšia). Po zápise do `zaznamy.json` doplň `"zapis": "<kľúč>"` – prehľad ukáže
  výskyt raz, pod trvalým kľúčom.
- `pokrytie` – cieľové úseky kníh (`snimky`, nepovinne `stlpce`, `dennik` = len tieto čítania). Čo je prečítané, berie
  nástroj z `rozsahy.jsonl` (`tools/rozsah.py`); bez `snimky` je pokrytie „neurčené“.
- `varianty` – skupiny rovnocenných tvarov mena pre `pripad.py hladaj` (+ ženské prípony -in, -ová); totožnosť nedokazujú.

Prípad ukladá len kľúče a ID – odkaz, snímku a stranu berie vždy zo `zaznamy.json` a `svazky.json`, takže oprava
odkazu sa prejaví bez prepisovania prípadu. Kontrola schémy a prepojení: `python3 -I tools/pripad.py kontrola [<id>]`.
