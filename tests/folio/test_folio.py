#!/usr/bin/env python3
"""Testy tools/folio.py (fólio/strana → snímka).
Spustenie z koreňa repozitára:
  python3 -I tests/folio/test_folio.py skills/ck-pedigree/tools
"""
import os, subprocess, sys
NASTROJ = os.path.join(sys.argv[1] if len(sys.argv) > 1 else "skills/ck-pedigree/tools", "folio.py")
ok = celkem = 0


def spust(*a):
    r = subprocess.run([sys.executable, "-I", NASTROJ, *a], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


def check(nazev, podminka, vystup=""):
    global ok, celkem
    celkem += 1
    ok += bool(podminka)
    print(("OK   " if podminka else "CHYBA"), nazev, "" if podminka else "\n" + vystup)


# dvoustrany: snímek 10 = 1v/2r … posun mezi oddíly se mění (vlepený list mezi 20r a 30r)
k, o = spust("10=1v", "20=10v", "31=20v", "15r", "25v")
check("interpolácia v úseku (posun sa medzi bodmi mení)", k == 0 and "fólio 15r → snímka ≈ 25" in o, o)
check("za posledným bodom predĺži posledný úsek", "fólio 25v → snímka ≈ 36 (medzi 36 a 37)" in o and "mimo známych bodov" in o, o)
k, o = spust("10=1r", "30=21r", "11r")
check("lineárne medzi bodmi (1 snímka = 1 list)", "snímka ≈ 20" in o, o)
k, o = spust("10=1r", "30=21r", "40r")
check("mimo bodov predĺži a upozorní", "snímka ≈ 49" in o and "mimo známych bodov (o 38 strán)" in o, o)
k, o = spust("10=5r", "7r")
check("jedna dvojica = dvojstrana s upozornením", "snímka ≈ 12" in o and "len jedna dvojica" in o, o)
k, o = spust("--pagina", "5=12", "15=32", "22")
check("paginácia", "strana 22 → snímka ≈ 10" in o, o)
k, o = spust("--pagina", "5=12v", "22")
check("paginácia bez r/v", k != 0 and "nerozumiem" in o, o)
k, o = spust("10=5r", "8=7r", "6r")
check("snímky idú proti fóliám – varovanie", "POZOR" in o, o)
k, o = spust("10=5r", "12=5r", "6r")
check("to isté fólio pri dvoch snímkach – chyba", k != 0 and "pri dvoch snímkach" in o, o)
k, o = spust("10=1r", "30=21r", "21v")
check("tvar pri 1: o 1 stranu", "(o 1 stranu)" in o, o)
k, o = spust("abc")
check("nezmysel – zrozumiteľná hláška", k != 0 and "nerozumiem" in o, o)
print(f"\n{ok} z {celkem} v poriadku")
sys.exit(0 if ok == celkem else 1)
