# Zaujímavosti a príbeh rodu

Kvôli tomuto rodina web číta. Tabuľka mien a dátumov nikoho nechytí, ale „prapradedo sa narodil 267 dní po svadbe“
alebo „rod žil sto rokov v jednom dome“ áno. Nečakaj s tým až na koniec výskumu.

## Zaujímavosti („fun facts“) – zbieraj priebežne
Kedykoľvek pri čítaní zápisu narazíš na niečo nezvyčajné, **hneď** to napíš do `data/zajimavosti.md` ako krátky odsek
a povedz to používateľovi ako príbeh. Po každom väčšom kole spusti `python3 -I tools/napady.py`. Nástroj prejde dáta
a vypíše námety (svadby krátko pred pôrodom, rod v jednom dome, sobáše príbuzných, dlhovekosť, epidémie…).
Každý námet si over v zápise, skôr než ho napíšeš.

Čo býva zaujímavé (všetko z jedného skutočného rodokmeňa):
| Typ | Príklad, ako to napísať |
|---|---|
| Svadby na poslednú chvíľu | tabuľka: svadba – dieťa – po koľkých dňoch (spočítaj presne); „presný zásah“: narodený 267 dní po svadbe – počatý zrejme vo svadobnú noc |
| Nemanželské deti, legitimácia | „Meno prežilo vďaka slobodnej matke“ – priezvisko sa dedilo po matke; poznámka o legitimácii na okraji zápisu |
| Sto rokov v jednom dome | rovnaké číslo domu cez 3–5 generácií, kto sa v ňom narodil a zomrel |
| Predok v rodokmeni viackrát | dedo a babka boli vzdialení príbuzní (`SAME`) – kde sa vetvy stretli |
| Nezvyčajné mená | krstné meno po svätici (a ako sa meno v matrikách skomolilo) |
| Významní svedkovia a krstní rodičia | radný, richtár, farár, vrchnostenský úradník na svadbe obyčajného remeselníka |
| Dišpenz | svadba s povolením od biskupa (príbuzenstvo, zákaz ohlášok, adventné obdobie) |
| Remeslá v rode | krajčíri, puškári, ranhojič, sládok… ako jeden odsek cez všetky rody |
| Osudy žien | dvakrát vdova počas desiatich rokov; slúžka, ktorá si vzala o 25 rokov staršieho vdovca |
| Deti, ktoré skoro prišli o rodičov | matka zomrela po pôrode, otec v epidémii – kto deti vychoval |
| Epidémie a vojny | cholera 1831/1855/1866, prusko-rakúska vojna 1866, španielska chrípka 1918 (príčina úmrtia v zápise!) |
| Moderná doba | civilný sobáš na úrade a povolenie súdu pre neplnoletú nevestu; presťahovanie do pohraničia po 1945 |
| Rodinné rozprávanie vs. matrika | „rodina hovorila Marie, v skutočnosti Anna“; potvrdená rodinná povesť („babka bola zo statku“) |
| Stratený začiatok | kde línia končí a prečo (zhorené knihy, nemanželské dieťa bez otca) |
| Noviny | výstrižok o vymenovaní, vyznamenaní, penzii, parte – pridaj obrázok do `dokumenty.json` |

Štýl: nadpis `## Krátký a zvědavý`, 2–5 viet, konkrétne dátumy a miesta, odkazy na osoby `[Jméno](/osoba/<slug>/)`.
Najlepšie 2–4 daj aj na úvod webu (`web.json` → `zajimavosti_na_uvodu`).
Citlivé veci z 20. storočia (samovraždy, choroby, rozvody, nemanželské deti u nedávno žijúcich) píš len so súhlasom
používateľa (`reference/soukromi.md`). `kontrola.py` ich stráži.

## Príbeh hlavného rodu
**Hlavný rod** je rod východiskovej osoby (rodné priezvisko, väčšinou rod č. 8 v `LINES`). Keď používateľ chce iný, nastav
`web.json` → `pribeh.rod`. Príbeh sa volá **„Príbeh <rodu v 2. páde>“** (Príbeh Novákovcov, Príbeh Dvořákovcov).
Má vlastnú položku v menu a je hlavnou vecou na úvodnej stránke.

**Kedy písať:** hneď ako má hlavný rod zhruba 5 generácií doložených matrikou. Nečakaj, kým bude „hotovo“, pretože príbeh
sa dá neskôr doplniť. `kontrola.py` na to upozorní. Používateľovi to ponúkni, aj keď predtým povedal „až bude viac údajov“.

**Postup:**
1. Zozbieraj materiál: fakty a poznámky osôb hlavného rodu, `SIDE`, zaujímavosti, `udaje_od_rodiny.md`,
   rodinné pamäti a dokumenty, novinové výstrižky.
2. Napíš **koncept do chatu** a nechaj si ho schváliť (dĺžka, tón, čo áno/nie). Pod koncept pripíš, čo je z matrík
   a čo od rodiny, a čo si vynechal ako citlivé. Až po schválení ho ulož.
3. Ulož do `data/pribeh.md`:
   ```markdown
   ---
   title: Príbeh Novákovcov
   lead: Jedna veta, ktorá zaujme – od koho ku komu príbeh vedie.
   ---

   ## Prológ v hmle (1700–1750)
   …
   ## Kováči z čísla 112 (1777–1874)
   …
   ```
4. Nastav `web.json` → `"pribeh": {"menu": "Príbeh Novákovcov", "rod": 8, "tlacitko": "Prečítať príbeh Novákovcov"}`
   a úvod (`uvod.nadpis`, 2–3 odseky lákadla, fotka; voliteľne `pribeh.nadpis_na_uvodu` a `pribeh.perex` – `web.md`).
   Bez úvodu sa na úvodnej stránke ukáže aspoň názov a `lead` príbehu. Nadpisy kapitol v tvare `## Názov (roky)`
   ukáže úvodná stránka ako kapitoly histórie.

**Ako má vyzerať** (osvedčený tvar, asi 800–1500 slov):
- Kapitoly po generáciách, od najstaršieho predka po dnešok. Nadpis = človek alebo jeho rola + roky
  („Krajčír z Holíc (asi 1756–1812)“, „Slúžka, ktorá zachránila meno“).
- Každá kapitola 1–3 krátke odseky: kde žil, čím sa živil, svadba, deti, niečo ľudské (zápis, svedok, nehoda, sťahovanie).
- Konkrétne: dátumy, miesta, čísla domov, citácie zo zápisu v úvodzovkách. Odkazy na osoby `[Jméno](/osoba/<slug>/)`
  (slugy vo `web/src/data/site.json`).
- Názvy obcí: archív a OpenStreetMap píšu napríklad „Veliš“, rodina a dnešná úradná podoba „Velíš“. Opýtaj sa, akú podobu
  rodina používa, a drž ju v celom texte.
- Poctivo: čo nevieme, napíš ako otázku alebo domnienku („zrejme“, „podľa rodiny“). Nič nevymýšľaj kvôli plynulosti.
- Na konci kapitola o dnešku: len mená a vzťahy žijúcich, bez podrobností.
- Ostatné rody dostanú svoj priestor na stránkach rodov (opis v `LINES`, `HYPOTEZY`) a v zaujímavostiach.
