# Priami predkovia podľa Kekulého čísel: 1 = východisková osoba (ten, pre koho rodokmeň robíme),
# otec osoby n má číslo 2n, matka 2n+1. Teda 2 = otec, 3 = matka, 4–7 starí rodičia, 8–15 pradedovia a prababky…
#
# Každá osoba:  číslo: dict(n="Meno Priezvisko", y="1850–1910", st="doc", f=[...], r=[...], note="...")
#   n    meno; ženy rodným priezviskom („Anna Dvořáková“), pri neistom čítaní otáznik („Marie Špalková (?)“)
#   y    roky života pre prehľady: "* 1931" (žije / úmrtie neznáme), "1850–1910", "asi 1720–1785", "1680 – pred 1740"
#   st   stav doloženia:  doc  = doložené prameňom čítaným priamo na snímke (matrika, druhopis, gruntovná kniha, sčítanie)
#                         prob = pravdepodobné (register, cudzí prepis, zhoda údajov – nie priamy doklad)
#                         fam  = údaj od rodiny / z rodinného dokumentu
#                         mh   = len z cudzieho rodokmeňa na internete (MyHeritage, Geni…) – neoverené
#                         unk  = neznáme (len miesto v rodokmeni)
#   f    fakty ako krátke vety: "* 12. 3. 1873 Hořice čp. 477", "kováč", "× 28. 1. 1897 Anna Stejskalová", "† 14. 5. 1902"
#        (* narodenie, × sobáš, † úmrtie – podľa týchto značiek web pozná sobáše a miesta pre mapu)
#   r    kľúče zápisov z data/zaznamy.json, ktoré osobu dokladajú
#   note poznámka: prečo je údaj neistý, rozpory, odkiaľ sa vzal
#   sex  len pri osobe 1: "M" alebo "F" (pri ostatných vyplýva z čísla)
# Žijúci ľudia: note="Žijúci." (žena: „Žijúca.“); čo web ukáže, určuje web.json „ochrana_zijucich“ (reference/soukromi.md)
# Neznámy otec nemanželského dieťaťa: dict(n="otec neuvedený", st="unk", f=[], note="…")

P = {
}

# Rody = osem vetiev podľa pradedov a prababiek (čísla 8–15). Doplňte, hneď ako ich poznáte:
# 8: ("Novákovci", "Jedna veta, kto to boli a odkiaľ – ukáže sa na webe pri rode."),
LINES = {
}

# Príbuzní mimo priamej línie (súrodenci, strýkovia…): k = číslo predka, ku ktorému patria.
# dict(k=16, n="Josef Novák (1865–1920)", t="Brat Jana. Kováč v …", r=["klic_zapisu"])
SIDE = [
]

# Rozpory a otvorené otázky (na web do „Čo hľadáme“) ako dvojice (otázka, odpoveď). Odpoveď začnite
# „Vyriešené: …“ (na webe sa skryje), „Hypotéza: …“ alebo „Otvorené: …“; „Priorita 1: …“ (2, 3) dá otázku
# aj na úvodnú stránku. Ide na web – nič citlivé.
# ("Kedy sa narodil Jan Novák?", "Otvorené: rodina hovorí 1850, v Holiciach 1848–1852 nenájdený.")
ISSUES = [
]

# Hypotézy o pôvode rodu nad rámec doloženej línie (zobrazia sa na stránke rodu):
# dict(rod=8, nadpis="Hypotéza: Novákovci z Lhoty", text="…", polozky=[("Jan Novák", "kmotor 1681…")], zaznamy=["klic"])
HYPOTEZY = [
]

# Predok v rodokmeni viackrát (príbuzní rodičia): {alias: hlavné číslo}, napr. {350: 140}
SAME = {}
