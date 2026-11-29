#!/usr/bin/env python3
"""Evidencia prečítaných rozsahov matrík (ck-pedigree) – data/rozsahy.jsonl, jeden JSON na riadok.
Načo: aby sa vedelo, ktoré snímky sú naozaj prečítané celé a ktoré len prelistované alebo hľadané v indexe
(reference/metodika.md → Evidencia pátrania). Zápis po každom čítaní, aj neúspešnom.

Každý záznam = jeden prechod časťou knihy:
  svazok   kľúč z data/svazky.json (alebo krátky popis, ak zväzok ešte nie je založený)
  snimky   "141-145" alebo "27" alebo "140,142" (čísla snímok tak, ako ich ukazuje portál)
  roky     skutočné roky/mesiace na snímkach, napr. "II/1777–IX/1778"
  obec     obec / oddiel knihy (nepovinné)
  typ      index    = prehľadaný register / index (negatívny výsledok nie je dôkaz)
           mena     = prečítaný len stĺpec mien (dieťa / ženích / zomrelý)
           cele     = prečítané celé zápisy (všetky stĺpce, čitateľné zväčšenie)
           nahlad   = len náhľad (nadpisy, roky, čísla strán)
           neuplne  = nečitateľná / neúplná / orezaná strana
  rozlisenie  plne | 100% | 50% | polovicne | …
  kto      ja | pomocnik
  hladane  koho / čo sme hľadali
  cast     ak sa čítala len časť snímky: „ľavá strana“, „len zápis 4. 7.“ … (zostava ju ukáže ako cele-cast)
  stlpce   ak sa čítali len niektoré stĺpce: zoznam oddelený čiarkou, napr.
           stlpce=kmotri alebo stlpce="meno,otec,kmotri". Odporúčané názvy: meno (dieťa / ženích / zomrelý), datum,
           dom, otec, matka, kmotri, svedkovia, vek, pricina, okraj (okrajové poznámky). Záznam so stĺpcami nie je
           „prečítané celé“ – zostava ho ukáže zvlášť; typ=mena bez stlpce znamená stlpce=meno.
  vysledok najdene | nenajdene | ciastocne | (krátky text)
  dennik   číslo riadku denníka (#)
  datum    RRRR-MM-DD
  pozn     voľná poznámka

Príkazy (z koreňa projektu):
  python3 -I tools/rozsah.py pridaj svazok=aron_12345 snimky=140-152 roky="I/1777–XII/1779" typ=cele \
          rozlisenie=plne kto=ja hladane="krst Jana Nováka (8)" vysledok=nenajdene dennik=40
  python3 -I tools/rozsah.py vypis [svazok]          – všetky záznamy (alebo len pre jeden zväzok)
  python3 -I tools/rozsah.py zostava svazok OD DO    – po snímkach: najlepšie pokrytie a medzery v rozsahu OD–DO
  python3 -I tools/rozsah.py zostava svazok OD DO --stlpec kmotri
                                                     – pokrytie jedného stĺpca (napr. hľadanie kmotra): prečítané,
                                                       len časť, len pomocník, neprečítané a ďalší krok
  python3 -I tools/rozsah.py pridaj … typ=mena stlpce=kmotri cast="pravá polovica sn. 31 neprečítaná" …
"""
import datetime
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUBOR = os.path.join(ROOT, "data", "rozsahy.jsonl")
TYPY = ("cele", "mena", "index", "nahlad", "neuplne")
PORADIE = {"cele": 5, "cele-cast": 4, "stlpce": 3, "mena": 3, "neuplne": 2, "nahlad": 1, "index": 0}


def stlpce_zoznam(z):
    """Stĺpce, ktoré záznam pokrýva: None = všetky (celé zápisy), inak množina názvov."""
    s = [x.strip().lower() for x in str(z.get("stlpce") or "").split(",") if x.strip()]
    if s:
        return set(s)
    if z.get("typ") == "mena":
        return {"meno"}
    return None


def nacitaj():
    if not os.path.exists(SUBOR):
        return []
    with open(SUBOR, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def snimky_mnozina(t):
    vys = set()
    for cast in str(t or "").replace(" ", "").split(","):
        if not cast:
            continue
        if "-" in cast:
            a, b = cast.split("-", 1)
            if a.isdigit() and b.isdigit():
                vys.update(range(int(a), int(b) + 1))
        elif cast.isdigit():
            vys.add(int(cast))
    return vys


def pridaj(args):
    z = {}
    for a in args:
        if "=" not in a:
            sys.exit(f"Chybný argument „{a}“ – očakávam kluc=hodnota")
        k, v = a.split("=", 1)
        z[k] = v
    if z.get("typ") not in TYPY:
        sys.exit(f"typ musí byť jeden z {', '.join(TYPY)}")
    for pov in ("svazok", "hladane", "vysledok"):
        if not z.get(pov):
            sys.exit(f"chýba {pov}=…")
    if not z.get("snimky") and not z.get("pozn"):
        sys.exit("chýba snimky=… (alebo aspoň pozn=… s presným rozsahom)")
    z.setdefault("kto", "ja")
    z.setdefault("datum", datetime.date.today().isoformat())
    if z.get("stlpce") and z.get("typ") == "cele":
        z["typ"] = "mena"   # celé zápisy = všetky stĺpce; vybrané stĺpce sa evidujú ako čiastočné čítanie
        print("pozn.: typ=cele so stlpce=… zapisujem ako typ=mena (čítané len vybrané stĺpce)")
    if z.get("dennik", "").lstrip("#").isdigit():
        z["dennik"] = int(z["dennik"].lstrip("#"))
    with open(SUBOR, "a", encoding="utf-8") as f:
        f.write(json.dumps(z, ensure_ascii=False) + "\n")
    print("zapísané:", json.dumps(z, ensure_ascii=False))


def vypis(svazok=None):
    for z in nacitaj():
        if svazok and z.get("svazok") != svazok:
            continue
        stl = f" stĺpce: {z['stlpce']}" if z.get("stlpce") else ""
        print(f"#{z.get('dennik', '?'):>5} {z.get('datum', '')} {z.get('svazok')} sn. {z.get('snimky', '–')} "
              f"[{z.get('roky', '')}] {z.get('typ')}/{z.get('rozlisenie', '?')}/{z.get('kto')}{stl} – "
              f"{z.get('hladane')}: {z.get('vysledok')}" + (f" ({z['pozn']})" if z.get("pozn") else ""))


def typ_zaznamu(z):
    """Typ pre zostavu: celé čítanie pomocníka, v polovičnom rozlíšení alebo len časti snímky nie je „cele“."""
    typ = z.get("typ")
    if typ == "cele" and z.get("kto") != "ja":
        typ = "mena"    # celé čítanie pomocníka platí len ako stĺpec mien, kým ho neoverím
    if typ == "cele" and str(z.get("rozlisenie", "")).startswith(("polov", "50")):
        typ = "mena"
    if typ == "cele" and z.get("cast"):
        typ = "cele-cast"
    if typ == "mena" and z.get("stlpce"):
        typ = "stlpce"
    return typ


def zostava(svazok, od, do):
    naj, stl = {}, {}
    for z in nacitaj():
        if z.get("svazok") != svazok:
            continue
        typ = typ_zaznamu(z)
        for s in snimky_mnozina(z.get("snimky")):
            if od <= s <= do and PORADIE.get(typ, -1) > PORADIE.get(naj.get(s, ""), -1):
                naj[s] = typ
            if od <= s <= do and typ == "stlpce":
                stl.setdefault(s, set()).update(stlpce_zoznam(z))
    print(f"Zväzok {svazok}, snímky {od}–{do}:")
    for typ in ("cele", "cele-cast", "stlpce") + TYPY[1:]:
        cisla = sorted(s for s, t in naj.items() if t == typ)
        if not cisla:
            continue
        if typ == "stlpce":   # vybrané stĺpce – vypísať, ktoré
            podla = {}
            for s in cisla:
                podla.setdefault(", ".join(sorted(stl.get(s, ()))), []).append(s)
            for nazvy, cc in podla.items():
                print(f"  {'stĺpce':8} {zhrn(cc)} (len: {nazvy})")
        else:
            print(f"  {typ:8} {zhrn(cisla)}")
    chyba = [s for s in range(od, do + 1) if s not in naj]
    print(f"  NEPREČÍTANÉ {zhrn(chyba) if chyba else '–'}")
    print("  (prečítané celé = len „cele“; ostatné riadky nie sú dôkaz, že tam zápis nie je –\n"
          "   reference/metodika.md → Evidencia pátrania)")


def zostava_stlpec(svazok, od, do, stlpec):
    """Pokrytie jedného stĺpca, napr. kmotri: celé zápisy alebo záznam s týmto stĺpcom."""
    stlpec = stlpec.strip().lower()
    PRI = {"ano": 3, "cast": 2, "pomocnik": 1}
    naj, casti = {}, {}
    for z in nacitaj():
        if z.get("svazok") != svazok:
            continue
        typ, kryje = z.get("typ"), stlpce_zoznam(z)
        if typ not in ("cele", "mena"):
            continue          # index, náhľad ani nečitateľná strana stĺpec nepokrývajú
        if kryje is not None and stlpec not in kryje:
            continue
        if z.get("kto") != "ja":
            stav = "pomocnik"
        elif str(z.get("rozlisenie", "")).startswith(("polov", "50")) or z.get("cast"):
            stav = "cast"
        else:
            stav = "ano"
        for s in snimky_mnozina(z.get("snimky")):
            if not od <= s <= do:
                continue
            if stav == "cast":
                casti.setdefault(s, []).append(z.get("cast") or f"rozlíšenie {z.get('rozlisenie')}")
            if PRI[stav] > PRI.get(naj.get(s), 0):
                naj[s] = stav
    print(f"Zväzok {svazok}, snímky {od}–{do}, stĺpec „{stlpec}“:")
    for stav, nazov in (("ano", "prečítané"), ("cast", "len časť"), ("pomocnik", "len pomocník (neoverené)")):
        cisla = sorted(s for s, t in naj.items() if t == stav)
        if cisla:
            print(f"  {nazov:26} {zhrn(cisla)}")
            if stav == "cast":
                for s in cisla:
                    print(f"      sn. {s}: {'; '.join(casti.get(s, []))}")
    chyba = [s for s in range(od, do + 1) if naj.get(s) != "ano"]
    print(f"  {'stĺpec NEPREČÍTANÝ':26} {zhrn([s for s in range(od, do + 1) if s not in naj]) or '–'}")
    print(f"  Ďalší krok: {'snímka ' + str(chyba[0]) if chyba else 'stĺpec je v celom rozsahu prečítaný'}")


def zhrn(cisla):
    useky, start, prev = [], None, None
    for c in cisla:
        if start is None:
            start = prev = c
        elif c == prev + 1:
            prev = c
        else:
            useky.append(f"{start}" if start == prev else f"{start}–{prev}")
            start = prev = c
    if start is not None:
        useky.append(f"{start}" if start == prev else f"{start}–{prev}")
    return ", ".join(useky)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cmd = sys.argv[1]
    if cmd == "pridaj":
        pridaj(sys.argv[2:])
    elif cmd == "vypis":
        vypis(sys.argv[2] if len(sys.argv) > 2 else None)
    elif cmd == "zostava" and len(sys.argv) == 7 and sys.argv[5] == "--stlpec":
        zostava_stlpec(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[6])
    elif cmd == "zostava" and len(sys.argv) == 5:
        zostava(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
