# Register kandidátov a zamietnutých hypotéz

Jedna karta = jedna sporná totožnosť alebo väzba (dvaja možní otcovia, dve Anny rovnakého mena v jednej obci,
neistý krst…). Pred plánovaním hľadania si kartu prečítaj: **zamietnuté hypotézy sa do nových plánov nevracajú**,
kým sa neobjaví nový doklad. Pri novom náleze kartu doplň (dátum, číslo denníka). Rovnaké mená detí, rozdielne veky
a druhé manželstvá rieš spolu na jednej karte. Karty číta `tools/uloha.py`: nadpis karty začína `## ` a obsahuje
číslo osoby v zátvorke, karta má riadok **Stav:** (otvorená karta zabráni, aby nástroj označil otázku za vyriešenú).

Keď otázku rozhoduje viac zápisov a osôb (menovci, dve rodiny jedného priezviska, kmotri a domy), môže mať karta
nepovinný riadok **Prípad:** s menom súboru `data/pripady/<id>.json` – výskyty osôb v zápisoch, priradenia
kandidátom a pokrytie kníh; prehľad `python3 -I tools/pripad.py prehlad <id>` (reference/metodika.md → Prípady
kandidátov). Karta bez tohto riadku funguje ako doteraz.

Vzor karty (v skutočnej karte bez odsadenia):

    ## K1 – Otec Jána Nováka (8), * 1850 Holice
    - **Prípad:** holice-novak-8      (nepovinné – len keď vedieš aj súbor data/pripady/holice-novak-8.json)
    - **Kandidáti:** Josef Novák (16), * 1820, kováč v Holiciach č. 12.
    - **Za:** sobáš 1849 – ženích Josef Novák z č. 12; krstní kmotri Jána sú Novákovci z č. 12.
    - **Proti:** krst Jána otca nemenuje (nemanželský?).
    - **Zamietnuté:** Josef Novák * 1818 Ostřetín – zomrel 1820 ako dieťa (úmrtie 1820, #31). Nevracať.
    - **Rozhodne:** okrajová poznámka o legitimácii v krste 1850, sobáš Jána (rodičia ženícha).
    - **Stav:** prob (istota u 8: otec = prob). **Denník:** #12, #31.

---
