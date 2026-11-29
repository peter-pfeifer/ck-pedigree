"""Test tools/trebon_rucne.py (SOA Třeboň – snímky na ručné stiahnutie) a jeho väzby na kontrola.py.

Z koreňa repozitára:
  python3 -I tests/trebon/test_trebon_rucne.py skills/ck-pedigree/tools
  (Windows: python -I -X utf8 …)
Postaví dočasný projekt, „exporty“ z DigiArchivu nahradí malými vymyslenými JPEG súbormi v dočasnom priečinku.
Nič nesťahuje a DigiArchiv neotvára (overí aj, že nástroj nemá sieťové volania).
"""
import json, os, re, shutil, subprocess, sys, tempfile, time

TOOLS = os.path.abspath(sys.argv[1])
PY = [sys.executable, "-I", "-X", "utf8"]
VYSLEDKY = []


def ma(nazev, ok, detail=""):
    ok = bool(ok)
    VYSLEDKY.append(ok)
    print(("OK  " if ok else "CHYBA ") + nazev + ("" if ok else f"\n    {str(detail)[-1500:]}"))


def jpeg(cesta, sirka, vyska, obsah=b"x"):
    """Najmenší „JPEG“, z ktorého nástroj prečíta rozmer (SOI, SOF0, EOI)."""
    sof = b"\xff\xc0\x00\x11\x08" + vyska.to_bytes(2, "big") + sirka.to_bytes(2, "big") + b"\x03" + b"\x01\x11\x00" * 3
    open(cesta, "wb").write(b"\xff\xd8" + sof + b"\xff\xfe\x00" + bytes([2 + len(obsah)]) + obsah + b"\xff\xd9")
    stare = time.time() - 60                                   # prehliadač už súbor dopísal
    os.utime(cesta, (stare, stare))


def projekt():
    tmp = tempfile.mkdtemp(prefix="trebon_")
    for d in ("data", "tools", "pracovni", "exporty"):
        os.makedirs(os.path.join(tmp, d))
    for n in ("trebon_rucne.py", "kontrola.py"):
        shutil.copy(os.path.join(TOOLS, n), os.path.join(tmp, "tools"))
    return tmp


def spust(tmp, *args):
    r = subprocess.run(PY + ["tools/trebon_rucne.py", *args], cwd=tmp, capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


src = open(os.path.join(TOOLS, "trebon_rucne.py"), encoding="utf-8").read()
ma("nástroj nemá sieťové volania", not re.search(r"\b(urllib|requests|socket|http\.client|urlopen)\b", src))

tmp = projekt()
try:
    zoznam = os.path.join(tmp, "data", "digiarchiv_na_stiahnutie.md")
    kod, out = spust(tmp, "pridaj", "--kniha", "1234", "--snimka", "56", "--zapis", "krst Jána Nováka 1790",
                     "--klic", "holice_krest_jan_novak_1790", "--popis", "Holice 2")
    text = open(zoznam, encoding="utf-8").read() if os.path.exists(zoznam) else ""
    ma("pridaj založí zoznam s hlavičkou a riadkom č. 1", kod == 0 and text.startswith("# Snímky zo SOA Třeboň")
       and "| 1 | Holice 2 (1234) | 56 | krst Jána Nováka 1790 | výrez – `holice_krest_jan_novak_1790` | čaká |" in text,
       out + text)
    kod, out = spust(tmp, "pridaj", "--kniha", "1234", "--snimka", "56", "57", "--zapis", "zápis | so zvislou čiarou")
    text = open(zoznam, encoding="utf-8").read()
    ma("druhý riadok č. 2, viac snímok, „|“ v texte nerozbije tabuľku", "| 2 | (1234) | 56, 57 | zápis / so zvislou čiarou | – | čaká |"
       in text, text)
    ma("upozorní, že snímka 56 už v zozname je", "už je v zozname (č. 1)" in out, out)
    kod, out = spust(tmp, "pridaj", "--kniha", "Holice", "--snimka", "5", "--zapis", "x")
    ma("kniha musí byť číslo z adresy", kod != 0 and "--kniha musí byť číslo" in out, out)

    kod, out = spust(tmp, "zoznam")
    stranka = open(os.path.join(tmp, "pracovni", "trebon_stiahnut.html"), encoding="utf-8").read()
    ma("stránka „Snímky z DigiArchivu na stiahnutie“", kod == 0 and "<h1>Snímky z DigiArchivu na stiahnutie</h1>" in stranka
       and "čaká 3 snímok" in out, out)   # 56 je v dvoch riadkoch
    ma("odkaz priamo na snímku v DigiArchive", "https://digi.ceskearchivy.cz/DA?lang=cs&amp;menu=3&amp;id=1234&amp;page=57" in stranka
       or "id=1234&page=57" in stranka, stranka[:2000])
    ma("stránka vysvetľuje, prečo sťahuje používateľ", "zakazujú sťahovanie nástrojom umelej inteligencie" in stranka)

    exp = os.path.join(tmp, "exporty")
    jpeg(os.path.join(exp, "export-1234-56.jpg"), 4000, 3000, b"a")
    jpeg(os.path.join(exp, "export-1234-57.jpg"), 1000, 800, b"b")       # menšie rozlíšenie
    kod, out = spust(tmp, "prevezmi", "--z", exp)
    ciel = os.path.join(tmp, "pracovni", "digiarchiv_export")
    ma("prevezmi: premenuje a presunie exporty", kod == 0 and sorted(os.listdir(ciel)) == ["1234_56.jpg", "1234_57.jpg"]
       and not os.listdir(exp), out)
    dennik = open(os.path.join(tmp, "data", "digiarchiv_stiahnute.md"), encoding="utf-8").read()
    ma("denník stiahnutí: 2 riadky s rozlíšením a číslom v zozname", dennik.count("\n| ") >= 3
       and "4000 × 3000 px" in dennik and "| č. 1 |" in dennik, dennik)
    ma("upozorní na menšie rozlíšenie", "menšie rozlíšenie (1000 × 800 px)" in out, out)
    jpeg(os.path.join(exp, "export-1234-56.jpg"), 4000, 3000, b"a")       # tá istá snímka znova
    kod, out = spust(tmp, "prevezmi", "--z", exp)
    ma("rovnaký export znova → kópiu zmaže, denník nezmení", "rovnaká snímka už je" in out and not os.listdir(exp)
       and open(os.path.join(tmp, "data", "digiarchiv_stiahnute.md"), encoding="utf-8").read() == dennik, out)
    kod, out = spust(tmp, "stav")
    ma("stav: čaká 0, stiahnuté 3 (56 v dvoch riadkoch)", "Čaká 0 snímok, stiahnutých 3" in out, out)

    # kontrola.py: zápisy zo SOA Třeboň bez výrezu podľa zoznamu
    zaz = [dict(klic=k, druh="N", datum="1790", nazev="x", shrnuti="x", odkaz=f"https://digi.ceskearchivy.cz/{kn}/{sn}")
           for k, kn, sn in (("holice_krest_jan_novak_1790", "1234", 56), ("ina_kniha_1800", "9999", 3))]
    json.dump(zaz, open(os.path.join(tmp, "data", "zaznamy.json"), "w", encoding="utf-8"))
    for n, d in (("prepisy.json", {z["klic"]: {"orig": "x", "cs": "x"} for z in zaz}), ("svazky.json", {}),
                 ("zvyrazneni.json", {})):
        json.dump(d, open(os.path.join(tmp, "data", n), "w", encoding="utf-8"))
    open(os.path.join(tmp, "data", "osoby.py"), "w", encoding="utf-8").write(
        "P = " + repr({1: dict(n="Ja", st="doc", r=[z["klic"] for z in zaz])}) + "\n")
    r = subprocess.run(PY + ["tools/kontrola.py"], cwd=tmp, capture_output=True, text=True, encoding="utf-8")
    out = r.stdout + r.stderr
    ma("kontrola: stiahnutá snímka bez výrezu → urobiť výrez (menom)",
       "SOA Třeboň – snímek stažený (seznam č. 1), výřez ještě není → udělat výřez: 1: holice_krest_jan_novak_1790" in out, out)
    ma("kontrola: zápis mimo zoznamu", "SOA Třeboň – není v seznamu ke stažení" in out, out)
    os.remove(os.path.join(ciel, "1234_56.jpg"))
    os.remove(os.path.join(ciel, "1234_57.jpg"))
    r = subprocess.run(PY + ["tools/kontrola.py"], cwd=tmp, capture_output=True, text=True, encoding="utf-8")
    ma("kontrola: nestiahnutá snímka → čaká na snímok od používateľa", "SOA Třeboň – čeká na snímek od uživatele" in r.stdout,
       r.stdout + r.stderr)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# starší projekt: zoznam ako oddiel „### 3b.“ v pláne
tmp = projekt()
try:
    open(os.path.join(tmp, "data", "plan_konsolidovany.md"), "w", encoding="utf-8").write(
        "# Plán\n\n### 3b. Snímky na stiahnutie\n| # | Kniha | Snímka | Zápis | Prečo | Stav |\n|---|---|---|---|---|---|\n"
        "| 7 | Holice 2 (1234) | 12 | krst | výrez – `holice_krest_x_1790` | čaká |\n\n## 4. Ďalšie\n| 9 | iné (5555) | 1 | x | y | z |\n")
    kod, out = spust(tmp, "zoznam")
    stranka = open(os.path.join(tmp, "pracovni", "trebon_stiahnut.html"), encoding="utf-8").read()
    ma("starší projekt: číta oddiel 3b v pláne (a nič za ním)", kod == 0 and "čaká 1 snímok" in out and "id=1234" in stranka
       and "5555" not in stranka, out)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n{sum(VYSLEDKY)} z {len(VYSLEDKY)} v poriadku")
sys.exit(0 if all(VYSLEDKY) else 1)
