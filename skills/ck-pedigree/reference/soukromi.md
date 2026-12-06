# Súkromie, etika a cudzie služby

## Žijúci ľudia
- Na webe len meno a rok narodenia (`note="Žijúci – len základné údaje."`; staršie `"Žijící – údaje jen základní."`). Žiadne adresy, telefóny, rodné čísla,
  zdravotné údaje, rozvody, nemanželské deti u žijúcich či nedávno zomrelých bez súhlasu rodiny.
- Citlivé veci z nedávnej minulosti (samovraždy, väznenie, choroby) – opýtaj sa používateľa, či a ako ich spomenúť.
- Matričné údaje staršie ako lehoty sú verejné, ale ohľaduplnosť platí aj pre ne (zbytočne nezosmiešňovať).

## Pred zverejnením webu prejdi s používateľom
`python3 -I tools/kontrola.py` hlási `CITLIVÉ` pri textoch z posledných ~100 rokov (samovražda, choroba, rozvod, dlhy,
nemanželské dieťa…), ktoré idú na web – v poznámkach osôb, v „Čo hľadáme“ (`ISSUES`), pri bočných príbuzných,
v zaujímavostiach a v príbehu.
Čo používateľ na webe schváli, zapíš úryvkom do `web.json` → `citlive_schvaleno` (`web.md`).
Údaje z rodinného stromu (GEDCOM) a od rodiny bývajú práve takéto – pre výskum áno, na web len so súhlasom.
1. Zoznam žijúcich osôb na webe a čo o nich web hovorí.
2. Rodinné fotky a dokumenty – súhlasia tí, ktorí sú na nich (alebo ich rodina)?
3. Prihlasovacia otázka a odpoveď (`web.json`) – nastavená a dosť ťažká?
4. Kontakt na webe – chce tam používateľ svoj e-mail?
Až potom zverejni (`npm run nasadit-cloudflare`, kto má web na Netlify, `npm run nasadit` – pozri `web.md`).

## Platené a cudzie služby (MyHeritage, Ancestry, Geni, FamilySearch)
- Prihlásenie, platby a predplatné rieši **len používateľ**. Skúšobná verzia sa po skončení automaticky platí – pripomeň,
  kedy končí a kde ju zrušiť.
- **Žiadne hromadné prechádzanie ani sťahovanie.** Skutočná skúsenosť: automatické stiahnutie ~180 záznamov z MyHeritage
  viedlo k zablokovaniu účtu „kvůli možnému zneužití“ – uprostred platenej skúšobnej doby. Čítaj len jednotlivé záznamy,
  ktoré sú potrebné, tempom človeka; radšej požiadaj používateľa o export (GEDCOM) alebo o konkrétne stránky.
- Údaje odtiaľto majú stav `mh` a vždy sa overujú v matrikách.

## Archívne portály
Sú zadarmo a verejné, ale servery majú obmedzené sily: sťahuj len snímky, ktoré naozaj čítaš, žiadne celé zväzky naraz,
paralelne maximálne pár požiadaviek. Citácia vždy až na úroveň snímky (aby sa to dalo skontrolovať).

## Dáta v gite a zdieľanie
Projekt obsahuje osobné údaje rodiny. Keď ho používateľ chce mať na GitHube, tak **len ako súkromné (private) repo**.
