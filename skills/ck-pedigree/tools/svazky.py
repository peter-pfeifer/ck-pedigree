#!/usr/bin/env python3
"""Zápis zväzku do data/svazky.json – spoločné pre aron_img.py, portafontium.py a ebadatelna.py (samo sa nespúšťa).

Existujúci záznam doplní, neprepíše: čo už je vyplnené (aj ručne), zostane; obnoví sa len počet snímok. Súbor sa
zapíše naraz (dočasný súbor a premenovanie), prerušenie ho nepoškodí.
"""
import json, os, sys


def zapis(path, kluc, zaznam, totoznost=None):
    """totoznost = celé id zväzku v archíve; keď záznam s týmto kľúčom patrí inému zväzku (iné id v url), nič nezapíše."""
    d = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig") as f:
            d = json.load(f)
    stary = d.get(kluc) or {}
    if totoznost and stary.get("url") and totoznost not in stary["url"]:
        sys.exit(f"Kľúč {kluc} v data/svazky.json už patrí inému zväzku ({stary.get('svazek')}, {stary['url']}) – "
                 "nič som nezapísal. Zapíš tento zväzok pod iným kľúčom cez tools/zapis.py svazky.")
    novy, ponechane = dict(stary), []
    for pole, hodnota in zaznam.items():
        if not novy.get(pole) or (pole == "snimku" and hodnota):
            novy[pole] = hodnota
        elif hodnota and novy[pole] != hodnota:
            ponechane.append(pole)
    if novy != stary:
        d[kluc] = novy
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    print(f"{kluc} -> {novy.get('svazek')}")
    if ponechane:
        print(f"  (už vyplnené {', '.join(ponechane)} som nechal, hoci archív uvádza iné; prepísať: tools/zapis.py svazky {kluc} … --sloucit)")
