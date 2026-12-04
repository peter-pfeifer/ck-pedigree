"""Test evidencie pátrania: tools/rozsah.py (prečítané rozsahy) a tools/uloha.py (stav úlohy pred hľadaním).

Z koreňa repozitára:
  python3 -I tests/evidencia/test_evidencia.py skills/ck-pedigree/tools
  (Windows: python -I -X utf8 …)
Postaví dočasný projekt s vymyslenou rodinou, skopíruje doň oba nástroje a spustí ich. Nič nesťahuje.
"""
import json, os, shutil, subprocess, sys, tempfile

TOOLS = os.path.abspath(sys.argv[1])
PY = [sys.executable, "-I", "-X", "utf8"]
VYSLEDKY = []


def ma(nazev, ok, detail=""):
    ok = bool(ok)
    VYSLEDKY.append(ok)
    print(("OK  " if ok else "CHYBA ") + nazev + ("" if ok else f"\n    {detail}"))


def projekt(osoby, zaznamy=(), kandidati="", farnosti=(), dennik=()):
    tmp = tempfile.mkdtemp(prefix="evidencia_")
    os.makedirs(os.path.join(tmp, "data"))
    os.makedirs(os.path.join(tmp, "tools"))
    for n in ("rozsah.py", "uloha.py"):
        shutil.copy(os.path.join(TOOLS, n), os.path.join(tmp, "tools"))
    open(os.path.join(tmp, "data", "osoby.py"), "w", encoding="utf-8").write("P = " + repr(osoby) + "\n")
    json.dump([dict(klic=k, druh=d, datum=dt, nazev=n) for k, d, dt, n in zaznamy],
              open(os.path.join(tmp, "data", "zaznamy.json"), "w", encoding="utf-8"), ensure_ascii=False)
    open(os.path.join(tmp, "data", "kandidati.md"), "w", encoding="utf-8").write(kandidati)
    json.dump(list(farnosti), open(os.path.join(tmp, "data", "farnosti.json"), "w", encoding="utf-8"), ensure_ascii=False)
    open(os.path.join(tmp, "data", "research_log.md"), "w", encoding="utf-8").write(
        "# Výzkumný deník\n\n| # | datum | zdroj | rozsah | hledáno | výsledek | citace |\n|---|---|---|---|---|---|---|\n"
        + "".join(f"| {i} | 2026-01-0{i} | ARON | sn. 1–9 | {h} | {v} | – |\n" for i, (h, v) in enumerate(dennik, 1)))
    return tmp


def spust(tmp, *args):
    r = subprocess.run(PY + list(args), cwd=tmp, capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


# ---------- rozsah.py ----------
tmp = projekt({1: dict(n="Ján Novák", st="doc")})
try:
    R = ["tools/rozsah.py", "pridaj", "svazok=aron_1", "kto=ja", "hladane=krst Jána Nováka (8)", "vysledok=nenajdene"]
    kod, out = spust(tmp, *R, "snimky=10-12", "roky=1850", "typ=cele", "rozlisenie=plne", "dennik=#7")
    zaznam = json.loads(open(os.path.join(tmp, "data", "rozsahy.jsonl"), encoding="utf-8").read().splitlines()[0])
    ma("pridaj zapíše riadok (dátum, dennik ako číslo)", kod == 0 and zaznam["dennik"] == 7 and zaznam["datum"], out)
    spust(tmp, *R, "snimky=13", "typ=cele", "rozlisenie=50%")                       # polovičné rozlíšenie
    spust(tmp, *R, "snimky=14", "typ=cele", "kto=pomocnik")                         # pomocník (neoverené)
    spust(tmp, *R, "snimky=15", "typ=cele", "cast=ľavá strana")                     # len časť snímky
    spust(tmp, *R, "snimky=16", "typ=index")
    spust(tmp, *R, "snimky=17", "typ=nahlad")
    kod, out = spust(tmp, *R, "snimky=18", "typ=cele", "stlpce=kmotri")
    ma("cele + stlpce → zapíše ako mena (len vybrané stĺpce)", "zapisujem ako typ=mena" in out, out)
    kod, out = spust(tmp, "tools/rozsah.py", "pridaj", "svazok=aron_1", "typ=vsetko", "hladane=x", "vysledok=y", "snimky=1")
    ma("neplatný typ → chyba", kod != 0 and "typ musí byť" in out, out)
    kod, out = spust(tmp, "tools/rozsah.py", "pridaj", "svazok=aron_1", "typ=cele", "vysledok=y", "snimky=1")
    ma("chýba hladane → chyba", kod != 0 and "chýba hladane" in out, out)
    kod, out = spust(tmp, "tools/rozsah.py", "zostava", "aron_1", "8", "20")
    ma("zostava: cele len 10–12", "cele     10–12" in out, out)
    ma("zostava: 50 % a pomocník nie sú „cele“ (mena 13–14)", "mena     13–14" in out, out)
    ma("zostava: len časť snímky = cele-cast", "cele-cast 15" in out, out)
    ma("zostava: stĺpce vypíše zvlášť", "stĺpce   18 (len: kmotri)" in out, out)
    ma("zostava: index a náhľad", "index    16" in out and "nahlad   17" in out, out)
    ma("zostava: NEPREČÍTANÉ 8–9, 19–20", "NEPREČÍTANÉ 8–9, 19–20" in out, out)
    kod, out = spust(tmp, "tools/rozsah.py", "zostava", "aron_1", "8", "20", "--stlpec", "kmotri")
    ma("--stlpec kmotri: prečítané 10–12 a 18", "prečítané                  10–12, 18" in out, out)
    ma("--stlpec kmotri: pomocník zvlášť, ďalší krok sn. 8", "len pomocník (neoverené)   14" in out
       and "Ďalší krok: snímka 8" in out, out)
    kod, out = spust(tmp, "tools/rozsah.py", "vypis", "aron_1")
    ma("vypis ukáže záznamy aj stĺpce", out.count("aron_1") == 7 and "stĺpce: kmotri" in out, out)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# ---------- uloha.py ----------
ZAZ = [("krst_jan_novak_1850", "N", "1850", "Křest Jána Nováka, Holice 1850"),
       ("krst_josef_novak_1820", "N", "1820", "Křest Josefa Nováka 1820")]
osoby = {
    8: dict(n="Ján Novák", st="doc", f=["* 1850 Holice"], r=["krst_jan_novak_1850"], istota=dict(krest="doc")),
    16: dict(n="Josef Novák", st="doc", f=["* 1820 Holice"], r=["krst_josef_novak_1820"]),
    17: dict(n="Anna Nováková", st="prob", f=["* asi 1825"]),
}
FAR = [{"obec": "Holice", "obdobie": "1800–1900", "fara": "Holice", "knihy": "ARON 1", "zdroj": "x", "overene": False}]
tmp = projekt(osoby, ZAZ, farnosti=FAR, dennik=[("krst (8)", "nájdený 1850")])
try:
    kod, out = spust(tmp, "tools/uloha.py", "8", "krst")
    ma("krst: istota doc + vlastný zápis → VYRIEŠENÁ s dokladom", "STAV ÚLOHY: VYRIEŠENÁ" in out
       and "doklad: krst_jan_novak_1850" in out, out)
    ma("denník: zmienka o osobe so stĺpcom výsledok", "denník #1: nájdený 1850" in out, out)
    ma("farnosť obce z faktov, neoverená označená", "farnosť: Holice" in out and "NEOVERENÉ" in out, out)
    kod, out = spust(tmp, "tools/uloha.py", "16", "krst")
    ma("krst bez istoty, ale zhoda mena so zápisom → OVERIŤ", "STAV ÚLOHY: OVERIŤ" in out, out)
    kod, out = spust(tmp, "tools/uloha.py", "8", "umrtie")
    ma("úmrtie bez údajov → OTVORENÁ", "STAV ÚLOHY: OTVORENÁ" in out, out)
    kod, out = spust(tmp, "tools/uloha.py", "8", "rodicia")
    ma("rodičia: otec doc bez istoty väzby, matka prob → ČIASTOČNE HOTOVÁ",
       "STAV ÚLOHY: ČIASTOČNE HOTOVÁ" in out and "chýba istota väzby" in out, out)
    kod, out = spust(tmp, "tools/uloha.py", "99", "krst")
    ma("neexistujúca osoba → chyba", kod != 0 and "neexistuje" in out, out)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

osoby[8]["istota"] = dict(krest="doc", otec="doc", matka="doc")
osoby[17] = dict(n="Anna Nováková", st="doc", f=["* 1825"])
KARTA = ("## K1 – Otec Jána Nováka (8), * 1850 Holice\n- **Kandidáti:** Josef (16)\n"
         "- **Zamietnuté:** Josef * 1818 – zomrel 1820 ako dieťa. Nevracať.\n- **Stav:** prob\n")
tmp = projekt(osoby, ZAZ)
try:
    kod, out = spust(tmp, "tools/uloha.py", "8", "rodicia")
    ma("rodičia: obaja doc s istotou väzby → VYRIEŠENÁ", "STAV ÚLOHY: VYRIEŠENÁ" in out, out)
finally:
    shutil.rmtree(tmp, ignore_errors=True)
tmp = projekt(osoby, ZAZ, kandidati=KARTA)
try:
    kod, out = spust(tmp, "tools/uloha.py", "8", "rodicia")
    ma("otvorená karta kandidátov → VYRIEŠENÁ znížené na OVERIŤ", "STAV ÚLOHY: OVERIŤ" in out
       and "KARTA: ## K1" in out, out)
    ma("karta: vypíše zamietnuté hypotézy", "Zamietnuté:** Josef * 1818" in out, out)
finally:
    shutil.rmtree(tmp, ignore_errors=True)
tmp = projekt(osoby, ZAZ, kandidati=KARTA.replace("**Stav:** prob", "**Stav:** VYRIEŠENÉ 2026-01-05 (#9)"))
try:
    kod, out = spust(tmp, "tools/uloha.py", "8", "rodicia")
    ma("uzavretá karta (VYRIEŠENÉ) stav neznižuje", "STAV ÚLOHY: VYRIEŠENÁ" in out, out)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# karty po česky aj po slovensky (zmiešané dáta): zamietnuté, uzavretý stav a téma karty v nadpise
for jazyk, zam, vyr, nadpis in (("cs", "**Zamítnuto:**", "VYŘEŠENO", "Křest Jana Nováka"),
                                 ("sk", "**Zamietnuté:**", "VYRIEŠENÉ", "Krst Jána Nováka")):
    karta = (f"## K2 – {nadpis} (8)\n- {zam} Jan * 1849 – iný Jan. Nevracať.\n- **Stav:** prob\n")
    tmp = projekt(osoby, ZAZ, kandidati=karta)
    try:
        kod, out = spust(tmp, "tools/uloha.py", "8", "krst")
        ma(f"karta {jazyk}: zamietnuté vypíše", f"{zam} Jan * 1849" in out and "pozri zamietnuté" in out, out)
        ma(f"karta {jazyk}: otvorená karta ku krstu zníži VYRIEŠENÁ na OVERIŤ", "STAV ÚLOHY: OVERIŤ" in out, out)
        kod, out = spust(tmp, "tools/uloha.py", "8", "umrtie")
        ma(f"karta {jazyk}: karta ku krstu sa úmrtia netýka", "karta k tejto otázke" not in out, out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    tmp = projekt(osoby, ZAZ, kandidati=karta.replace("**Stav:** prob", f"**Stav:** {vyr} 2026-01-05 (#9)"))
    try:
        kod, out = spust(tmp, "tools/uloha.py", "8", "krst")
        ma(f"karta {jazyk}: uzavretá karta ({vyr}) stav neznižuje", "STAV ÚLOHY: VYRIEŠENÁ" in out, out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

# karta k sobášu (nadpis po česky aj po slovensky) sa krstu netýka
for nadpis in ("Svatba Jana Nováka", "Svadba Jána Nováka", "Sňatek Jana Nováka", "Sobáš Jána Nováka"):
    tmp = projekt(osoby, ZAZ, kandidati=f"## K3 – {nadpis} (8)\n- **Stav:** prob\n")
    try:
        kod, out = spust(tmp, "tools/uloha.py", "8", "krst")
        ma(f"karta „{nadpis}“: krst ostáva VYRIEŠENÁ", "STAV ÚLOHY: VYRIEŠENÁ" in out, out)
        kod, out = spust(tmp, "tools/uloha.py", "8", "sobas")
        ma(f"karta „{nadpis}“: patrí k sobášu", "karta k tejto otázke nie je uzavretá" in out, out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

print(f"\n{sum(VYSLEDKY)} z {len(VYSLEDKY)} v poriadku")
sys.exit(0 if all(VYSLEDKY) else 1)
