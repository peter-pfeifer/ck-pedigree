"""Test súhrnu chýbajúcich výrezov a rámčekov v tools/kontrola.py (podľa archívu, --obrazky).

Z koreňa repozitára:
  python3 -I tests/kontrola/test_vyrezy.py skills/ck-pedigree/tools/kontrola.py
  (Windows: python -I -X utf8 …)
Postaví dočasný projekt so zápismi z rôznych archívov bez výrezov, skopíruje doň kontrola.py a spustí ho.
"""
import json, os, shutil, subprocess, sys, tempfile

KONTROLA = os.path.abspath(sys.argv[1])
PY = [sys.executable, "-I", "-X", "utf8"]
VYSLEDKY = []
ODKAZY = {"mza": "https://www.mza.cz/actapublica/matrika/detail/1?image=x", "aron": "https://aron.vychodoceskearchivy.cz/apu/x",
          "fs": "https://www.familysearch.org/ark:/x", "ine": "https://example.org/x"}
POCTY = {"mza": 5, "aron": 2, "fs": 1, "ine": 1}


def projekt(vyrez_bez_ramceka=()):
    tmp = tempfile.mkdtemp(prefix="kontrola_vyrezy_")
    os.makedirs(os.path.join(tmp, "data"))
    os.makedirs(os.path.join(tmp, "tools"))
    os.makedirs(os.path.join(tmp, "vyrezy"))
    zaz = [dict(klic=f"{a}_{i}", druh="N", datum="1900", nazev="x", shrnuti="x", odkaz=ODKAZY[a])
           for a, n in POCTY.items() for i in range(n)]
    for k in vyrez_bez_ramceka:
        zaz.append(dict(klic=k, druh="N", datum="1900", nazev="x", shrnuti="x", odkaz=ODKAZY["ine"]))
        open(os.path.join(tmp, "vyrezy", k + ".jpg"), "wb").write(b"x")
    open(os.path.join(tmp, "data", "osoby.py"), "w", encoding="utf-8").write(
        "P = " + repr({1: dict(n="Ja", st="doc", r=[z["klic"] for z in zaz])}) + "\n")
    for n, d in (("zaznamy.json", zaz), ("prepisy.json", {z["klic"]: {"orig": "x", "cs": "x"} for z in zaz}),
                 ("svazky.json", {}), ("zvyrazneni.json", {})):
        json.dump(d, open(os.path.join(tmp, "data", n), "w", encoding="utf-8"))
    shutil.copy(KONTROLA, os.path.join(tmp, "tools", "kontrola.py"))
    return tmp


def spust(tmp, *args):
    r = subprocess.run(PY + ["tools/kontrola.py", *args], cwd=tmp, capture_output=True, text=True, encoding="utf-8")
    return r.stdout + r.stderr


def ma(nazev, ok, detail=""):
    ok = bool(ok)
    VYSLEDKY.append(ok)
    print(("OK  " if ok else "CHYBA ") + nazev + ("" if ok else f"\n    {detail}"))


tmp = projekt(vyrez_bez_ramceka=("ram_0", "ram_1", "ram_2", "ram_3"))
try:
    out = spust(tmp)
    ma("súhrn: chýba výrez u 9 zápisov podľa archívu", "chýba výrez pri 9 zápisoch – podľa archívu" in out, out)
    ma("MZA (5) len počtom s radou", "MZA – výrez len zo snímky obrazovky v prehliadači: 5\n" in out, out)
    ma("ARON vypísaný menami (výrez ide urobiť hneď)", "ARON (SOA Zámrsk): 2: aron_0, aron_1" in out, out)
    ma("FamilySearch (1) – malá skupina menom", "FamilySearch – výrez zo snímky obrazovky v prehliadači: 1: fs_0" in out, out)
    ma("iný archív menom", "iné: 1: ine_0" in out, out)
    ma("žiadny riadok po zápise „chýba výrez vyrezy/…“", "výřez vyrezy/" not in out and "výrez vyrezy/" not in out, out)
    ma("rámček: súhrn so zmienkou o --obrazky", "chýba rámček pri 4 zápisoch s výrezom (tools/ramecek.py) – zoznam: kontrola.py --obrazky" in out, out)
    out = spust(tmp, "--obrazky")
    ma("--obrazky vypíše aj MZA menami", "MZA – výrez len zo snímky obrazovky v prehliadači: 5: mza_0, mza_1" in out, out)
    ma("--obrazky vypíše rámčeky menami", "ram_0, ram_1, ram_2, ram_3" in out, out)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n{sum(VYSLEDKY)} z {len(VYSLEDKY)} v poriadku")
sys.exit(0 if all(VYSLEDKY) else 1)
