#!/usr/bin/env python3
"""Fólio alebo strana → číslo snímky: odhad z niekoľkých dvojíc, ktoré si už v knihe videl.

Použitie:
  folio.py <snímka>=<fólio> [<snímka>=<fólio> …] <hľadané fólio> [<hľadané fólio> …] [--pagina]
      fólio: 12 alebo 12r = líce listu 12, 12v = rub; s --pagina sú to čísla strán (paginácia), nie fóliá.
      Príklad: folio.py 14=5r 31=13v 52=24r 9v 20r  → odhad snímky pre fólio 9v a 20r

Otvor 2–3 snímky v rôznych častiach knihy (pri knihách písaných po obciach v oddiele tej obce), zapíš dvojice
snímka=fólio a nástroj dopočíta snímku lineárne medzi najbližšími známymi bodmi – posun, ktorý sa v knihe mení
(vlepené listy, chýbajúce snímky, oddiely obcí), tak nevadí, kým máš dvojicu pred hľadaným miestom aj za ním.
Mimo známych bodov predĺži najbližší úsek a upozorní. Výsledok je odhad: na snímke vždy over číslo listu.
Dvojice z rôznych oddielov s vlastným číslovaním nemiešaj – pre každý oddiel spusti nástroj zvlášť.
Bez siete, nič nezapisuje.
"""
import re, sys

FOLIO = re.compile(r"(\d+)\s*([rv]?)", re.I)


def pocet(n, jeden, dva, vela):
    """Slovenský tvar podľa počtu: 1 / 2–4 / 0 a 5+ (1 strana, 2 strany, 5 strán)."""
    return f"{n} " + (jeden if n == 1 else dva if 2 <= n <= 4 else vela)


def poradi(text, pagina=False):
    """Poradie strany v knihe: fólio n r = 2n, n v = 2n + 1; strana (pagina) p = p."""
    m = FOLIO.fullmatch(text.strip())
    if not m or (pagina and m.group(2)):
        raise ValueError(text)
    n = int(m.group(1))
    return n if pagina else 2 * n + (m.group(2).lower() == "v")


def odhad(dvojice, cil):
    """(snímka, poznámka) pre poradie cil z dvojíc [(poradie, snímka)] zoradených podľa poradia."""
    if len(dvojice) == 1:   # jediný bod: dvoustrana = 2 stránky na snímek (nejčastější u skenů knih)
        p, s = dvojice[0]
        return s + (cil - p) / 2, "len jedna dvojica – počítam s 2 stranami na snímku (dvojstrana); pridaj druhú"
    for (p0, s0), (p1, s1) in zip(dvojice, dvojice[1:]):
        if p0 <= cil <= p1:
            return s0 + (s1 - s0) * (cil - p0) / (p1 - p0), ""
    (p0, s0), (p1, s1) = dvojice[:2] if cil < dvojice[0][0] else dvojice[-2:]
    hrana = dvojice[0][0] if cil < dvojice[0][0] else dvojice[-1][0]
    o = pocet(abs(cil - hrana), "stranu", "strany", "strán")
    return s0 + (s1 - s0) * (cil - p0) / (p1 - p0), f"mimo známych bodov (o {o}) – pridaj dvojicu bližšie"


def main(argv):
    for s in (sys.stdout, sys.stderr):   # UTF-8 výstup i na Windows bez -X utf8
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    pagina = "--pagina" in argv
    argv = [a for a in argv if a != "--pagina"]
    if not argv or argv[0] in ("-h", "--help"):
        sys.exit(__doc__.strip())
    zname, hledane = [], []
    try:
        for a in argv:
            if "=" in a:
                s, f = a.split("=", 1)
                zname.append((poradi(f, pagina), int(s), f.strip()))
            else:
                hledane.append((poradi(a, pagina), a))
    except ValueError as e:
        sys.exit(f"nerozumiem „{e}“ – dvojice píš ako snímka=fólio (14=5r, 31=13v), hľadané fólio ako 30r"
                 + (" (s --pagina len čísla strán, bez r/v)" if pagina else ""))
    if not zname or not hledane:
        sys.exit("potrebujem aspoň jednu dvojicu snímka=fólio a aspoň jedno hľadané fólio (folio.py -h)")
    zname = sorted({(p, s): (p, s, f) for p, s, f in zname}.values())   # tá istá dvojica dvakrát = raz
    for (p0, s0, f0), (p1, s1, f1) in zip(zname, zname[1:]):
        if p0 == p1 and s0 != s1:
            sys.exit(f"fólio {f0} je pri dvoch snímkach ({s0} a {s1}) – oprav dvojice")
        if s1 < s0:
            print(f"POZOR: snímka {s1} ({f1}) je pred snímkou {s0} ({f0}) – iný oddiel s vlastným číslovaním, "
                  "alebo preklep? Oddiely počítaj zvlášť.")
    body = [(p, s) for p, s, _ in zname]
    for p, text in hledane:
        s, pozn = odhad(body, p)
        n = round(s)
        rozpeti = "" if abs(s - n) < 0.25 else f" (medzi {int(s)} a {int(s) + 1})"
        print(f"{'strana' if pagina else 'fólio'} {text} → snímka ≈ {n}{rozpeti}" + (f"  – {pozn}" if pozn else ""))
    print("Odhad – na snímke over číslo listu; keď nesedí, pridaj tú dvojicu a spusti znova.")


if __name__ == "__main__":
    main(sys.argv[1:])
