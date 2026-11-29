"""Testy novějších voleb GEDCOM exportu: --url, --ciste, alternativní jména, poznámka po oddílech, boční příbuzní v rodinách
(SIDE, RODINY), tools/ged_potomci.py a kontrola RODINY v tools/kontrola.py.

Z kořene repozitáře:
  python3 -I tests/gedcom/test_ck_gedcom.py
  (Windows: python -I -X utf8 tests/gedcom/test_ck_gedcom.py)
Každý případ si postaví dočasný projekt přes novy_projekt.py s vymyšlenou rodinou Novákových, spustí nástroj
a zkontroluje výstup. Nic nestahuje.
"""
import json, os, re, subprocess, sys, tempfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOLS = os.path.join(REPO, "skills", "ck-pedigree", "tools")
PY = [sys.executable, "-I", "-X", "utf8"]
vysledky = []


def ok(nazev, podminka, detail=""):
    vysledky.append(bool(podminka))
    print(("OK   " if podminka else "CHYBA"), nazev, "" if podminka else detail)


OSOBY = '''
P = {
 1: dict(n="Karel Novák", y="1900–1970", st="doc", f=["* 3. 5. 1900 Holice čp. 5", "× 1925 Holice Marie Králová",
         "† (nedohledáno)", "zámečník"], r=["holice_krest_karel_novak_1900", "holice_umrti_karel_novak_1970"],
         cz="Karel Novak", varianty=["Carolus Nowak"]),
 2: dict(n="Josef Novák starší", y="1870–1940", st="doc", f=["* 1870 Holice", "× 1895 Holice Anna Malá", "† 1940 Holice"]),
 3: dict(n="Anna Malá", y="1875–1950", st="doc", f=["* 1875 Holice", "× 1895 Holice Josef Novák", "† 1950 Holice"]),
 4: dict(n="Václav Novák", y="1840–1900", st="doc", f=["* 1840 Holice", "× 1865 Holice Marie Dvořáková", "† 1900 Holice"],
         note=[("Původ", "Rodina z Holic."), ("Otevřené otázky", ["první", "druhá"])]),
 5: dict(n="Marie Dvořáková", y="1845–1910", st="doc", f=["* 1845 Holice", "† 1910 Holice"]),
}
SIDE = [
 dict(k=2, n="Antonín Novák (1858–1910)", t="syn Václava (4)", r=["holice_krest_antonin_novak_1858"], cz="Anton Novak"),
 dict(k=2, n="Božena Nováková (1862–1915)", t="sestra Josefa (2)"),
 dict(k=2, n="Emil Novák (1864–1910)", t="možná bratr Josefa (2)"),
 dict(k=2, n="Rudolf Novák (1866–1920)", t="pravděpodobně bratr Josefa (2)"),
 dict(k=2, n="Hana Nováková (1870–1915)", t="jen se jmenuje stejně"),
 dict(id="s_marta", k=1, n="Marta Králová (1875–1915)", t="druhá manželka", sex="F"),
 dict(id="s_lida", k=1, n="Lída Nováková (1895–1915)", t="dcera", sex="F"),
 dict(id="s_olga", k=1, n="Olga Nováková (1897–1918)", t="dcera", varianty=["Johanna Nowak"]),
 dict(id="s_ruzena", k=2, n="Růžena Kovářová (1872–1915)", t="první manželka"),
 dict(id="s_pavel", k=2, n="Pavel Novák (1898–1918)", t="syn", sex="M"),
 dict(id="s_vera", k=1, n="Věra Nováková (* 1999)", t="žije", sex="F"),
 dict(id="s_dite", k=1, n="Tomáš Nováček (* 2020)", t="žije"),
]
RODINY = [
 dict(husb=1, wife="s_marta", deti=["s_lida", "s_olga"]),
 dict(husb=2, wife="s_ruzena", deti=[], rozvod=True, misto="Holice"),
 dict(husb=2, wife=3, deti=["s_pavel"]),
 dict(husb=1, wife="s_vera", deti=["s_dite"]),
]
'''

ZAZNAMY = [
    dict(klic="holice_krest_karel_novak_1900", svazek="s1", snimek=12, druh="N", datum="3. 5. 1900",
         nazev="Křest Karla Nováka", shrnuti="Karel, syn Josefa Nováka.", odkaz="https://example.org/snimek/12"),
    dict(klic="holice_umrti_karel_novak_1970", svazek="s1", snimek=40, druh="Z", datum="1970",
         nazev="Úmrtí Karla Nováka", shrnuti="Zemřel v Holicích."),
    dict(klic="holice_krest_antonin_novak_1858", svazek="s2", snimek=3, druh="N", datum="1868",
         nazev="Křest Antonína Nováka", shrnuti="Antonín, syn Václava.", odkaz="https://example.org/snimek/3"),
]
SVAZKY = {"s1": dict(archiv="Archiv Příklad", portal="Portál", svazek="N Holice 1890–1910, sign. 1234",
                     url="https://example.org/kniha1"),
          "s2": dict(archiv="Archiv Příklad", portal="Portál", svazek="N Holice 1860–1870")}
MISTA = {"Holice": dict(re="Holic", dotaz="Holice, Česko", lat=50.0663, lon=15.9859,
                        osm="Holice, okres Pardubice, Pardubický kraj, 534 01, Česko")}


def projekt(osoby=OSOBY):
    d = os.path.join(tempfile.mkdtemp(prefix="ck_gedcom_"), "projekt")
    r = subprocess.run(PY + [os.path.join(TOOLS, "novy_projekt.py"), d], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    data = os.path.join(d, "data")
    open(os.path.join(data, "osoby.py"), "w", encoding="utf-8").write(osoby)
    for name, obj in (("zaznamy.json", ZAZNAMY), ("svazky.json", SVAZKY), ("mista.json", MISTA)):
        json.dump(obj, open(os.path.join(data, name), "w", encoding="utf-8"), ensure_ascii=False)
    return d


def export(d, *args, out="x.ged"):
    cesta = os.path.join(d, "pracovni", out)
    r = subprocess.run(PY + [os.path.join(d, "tools", "ged_export.py"), "--bez-obrazku", "--vystup", cesta, "--prepsat",
                             *args], capture_output=True, text=True, encoding="utf-8", cwd=d)
    assert r.returncode == 0, r.stdout + r.stderr
    return open(cesta, encoding="utf-8").read(), cesta, r.stdout


def bloky(ged):
    out = {}
    for b in re.split(r"(?m)^(?=0 )", ged):
        m = re.match(r"0 (@[^@]+@) (\w+)", b)
        if m:
            out[m[1]] = b
    return out


def rodina(b, h, w):
    """Blok FAM s daným manželem a manželkou (None = nemá)."""
    for k, t in b.items():
        if k.startswith("@F"):
            hh = re.search(r"(?m)^1 HUSB (\S+)", t)
            ww = re.search(r"(?m)^1 WIFE (\S+)", t)
            if (hh and hh[1]) == h and (ww and ww[1]) == w:
                return t
    return None


def deti(t):
    return re.findall(r"(?m)^1 CHIL (\S+)", t or "")


def x_ref(jmeno_cast, b):
    return next((k for k, t in b.items() if k.startswith("@X") and jmeno_cast in t.split("\n", 3)[1]), None)


def test_url():
    d = projekt()
    ged0, _, _ = export(d)
    ged, _, _ = export(d, "--url")
    ok("--url: PAGE je adresa snímku", re.search(r"(?m)^\d PAGE https://example.org/snimek/12$", ged) is not None)
    ok("--url: bez odkazu zápisu adresa svazku", re.search(r"(?m)^\d PAGE https://example.org/kniha1$", ged) is not None)
    ok("--url: název zdroje „zápis — adresa“", "1 TITL Křest Karla Nováka — https://example.org/snimek/12" in ged)
    ok("--url: zdroj je zápis (3 zdroje)", len(re.findall(r"(?m)^0 @S\d+@ SOUR", ged)) == 3)
    ok("bez --url: PAGE jako dřív (snímek …)", "PAGE snímek 12 – Křest Karla Nováka" in ged0
       and "https://example.org/snimek/12" in ged0 and "TITL Křest Karla Nováka —" not in ged0)
    ok("bez --url: zdroj je svazek", len(re.findall(r"(?m)^0 @S\d+@ SOUR", ged0)) == 2)


def test_ciste():
    d = projekt()
    ged0, _, _ = export(d)
    ged, _, vyp = export(d, "--ciste")
    b = bloky(ged)
    ok("bez --ciste poznámky jsou", re.search(r"(?m)^\d+ NOTE", ged0) is not None)
    ok("--ciste: žádné NOTE", re.search(r"(?m)^\d+ NOTE", ged) is None, re.findall(r"(?m)^\d+ NOTE.*", ged)[:3])
    ok("--ciste: bez ADDR", re.search(r"(?m)^\d+ ADDR", ged) is None)
    ok("--ciste: událost bez data a místa vypadne", "1 DEAT" not in b["@I1@"], b["@I1@"])
    ok("--ciste: událost s datem a místem zůstane", "1 BIRT\n2 DATE 3 MAY 1900\n2 PLAC Holice" in b["@I1@"])
    ok("--ciste: nejistý boční příbuzný vypadne", "Emil" not in ged and "Hana" not in ged)
    ok("--ciste: pravděpodobný bratr zůstane", "Rudolf" in ged and "Antonín" in ged and "Božena" in ged)
    ok("--ciste: povolání zůstane", "1 OCCU zámečník" in b["@I1@"])
    ok("--ciste: zápis o úmrtí citován u osoby", "SOUR" in b["@I1@"] and "Úmrtí Karla" in ged)
    ok("bez --ciste: nejistý boční příbuzný jako poznámka", "Emil Novák" in ged0)
    ok("--ciste: žijící zůstanou chránění", "Věra" not in ged and "Tomáš" not in ged and "RESN privacy" in ged)


def test_jmena():
    d = projekt()
    ged, _, _ = export(d)
    b = bloky(ged)
    i1 = b["@I1@"]
    ok("cz → NAME TYPE aka", "1 NAME Karel /Novak/\n2 TYPE aka" in i1, i1[:300])
    ok("varianty → NAME TYPE aka", "1 NAME Carolus /Nowak/\n2 TYPE aka" in i1)
    ok("hlavní jméno beze změny", "1 NAME Karel /Novák/\n2 GIVN Karel\n2 SURN Novák" in i1)
    i2 = b["@I2@"]
    ok("„starší“ je NSFX, ne příjmení", "1 NAME Josef /Novák/ starší\n2 GIVN Josef\n2 SURN Novák\n2 NSFX starší" in i2, i2[:200])
    anton = b[x_ref("Antonín", b)]
    ok("cz u bočního příbuzného → aka", "1 NAME Anton /Novak/\n2 TYPE aka" in anton, anton)
    dar = b[x_ref("Olga", b)]
    ok("varianty u bočního příbuzného → aka", "1 NAME Johanna /Nowak/\n2 TYPE aka" in dar, dar)
    ok("poznámka po oddílech jako prostý text",
       "1 NOTE Původ: Rodina z Holic. Otevřené otázky: první druhá" in b["@I4@"], b["@I4@"])


def test_side_a_rodiny():
    d = projekt()
    ged, _, _ = export(d)
    b = bloky(ged)
    f45 = rodina(b, "@I4@", "@I5@")
    ant, boz, rud = (x_ref(n, b) for n in ("Antonín", "Božena", "Rudolf"))
    ok("SIDE „syn … (4)“ = dítě v rodině 4×5", f45 and ant in deti(f45) and "@I2@" in deti(f45), f45)
    ok("SIDE „sestra … (2)“ = sourozenec v rodině rodičů", boz in deti(f45), f45)
    ok("SIDE „pravděpodobně bratr (2)“ se připojí", rud in deti(f45))
    ok("nejistý vztah se nepřipojí", x_ref("Emil", b) is None and "Emil Novák" in b["@I2@"])
    ok("nezařazený SIDE zůstane poznámkou u osoby", "Příbuzný: Hana Nováková" in b["@I2@"])
    ok("zařazený SIDE už není poznámkou", "Příbuzný: Antonín" not in b["@I2@"])
    ok("boční příbuzný má FAMC, narození a pohlaví",
       re.search(r"1 FAMC @F\d+@", b[ant]) and "1 BIRT\n2 DATE 1858" in b[ant] and "1 SEX M" in b[ant], b[ant])
    ok("pohlaví z textu (sestra → F)", "1 SEX F" in b[boz] and "1 SEX M" in b[rud])
    ok("zdroj bočního příbuzného citován", "1 SOUR @S" in b[ant])
    # RODINY
    eva, sil, dar = (x_ref(n, b) for n in ("Marta", "Lída", "Olga"))
    fe = rodina(b, "@I1@", eva)
    ok("RODINY: nová rodina s dětmi", fe and deti(fe) == [sil, dar], fe)
    ok("RODINY: sex u SIDE", "1 SEX F" in b[eva] and "1 SEX U" in b[dar])
    ok("RODINY: osoba má FAMS a dítě FAMC", "1 FAMS" in b[eva] and "1 FAMC" in b[sil])
    ruz = x_ref("Růžena", b)
    fr = rodina(b, "@I2@", ruz)
    ok("RODINY: rozvod → DIV", fr and "1 DIV Y" in fr, fr)
    ok("RODINY: místo sňatku", fr and "1 MARR\n2 PLAC Holice, okres Pardubice, Pardubický kraj, Česko" in fr
       or fr and "1 MARR\n2 PLAC Holice" in fr, fr)
    f23 = rodina(b, "@I2@", "@I3@")
    pav = x_ref("Pavel", b)
    n23 = [k for k, t in b.items() if k.startswith("@F") and "1 HUSB @I2@" in t and "1 WIFE @I3@" in t]
    ok("RODINY: existující pár nevytvoří druhou rodinu", len(n23) == 1, n23)
    ok("RODINY: do existující rodiny doplní děti", f23 and pav in deti(f23) and "@I1@" in deti(f23), f23)
    # žijící
    jana = x_ref("Žijící", b)
    fj = next((t for t in b.values() if "1 HUSB @I1@" in t and jana and f"1 WIFE {jana}" in t), None)
    ok("RODINY: žijící jako „Žijící osoba“ s RESN", jana and "RESN privacy" in b[jana] and "Věra" not in ged
       and "Tomáš" not in ged and "Nováček" not in ged, b.get(jana))
    ok("RODINY: rodina se žijícím je chráněná a bez rozvodu", fj and "RESN privacy" in fj)
    ged_z, _, _ = export(d, "--zijici")
    ok("--zijici: žijící boční příbuzní s údaji", "Věra /Nováková/" in ged_z and "Tomáš /Nováček/" in ged_z)
    # --koren
    gk, _, _ = export(d, "--koren", "2")
    bk = bloky(gk)
    ok("--koren: rodina z RODINY jen s osobou z větve", "Růžena" in gk and "Pavel" in gk and "Marta" not in gk
       and "@I1@" not in bk)
    ok("--koren: výsledek je platný (všechny odkazy existují)",
       all(r in bk for r in set(re.findall(r"@[IXFS]\d+@", gk))))
    ok("výstup je platný (všechny odkazy existují)", all(r in b for r in set(re.findall(r"@[IXFSR]\d+@", ged))))
    ok("jeden TRLR", ged.count("0 TRLR") == 1)


def test_potomci():
    d = projekt()
    ged, cesta, _ = export(d)
    out = os.path.join(d, "pracovni", "potomci.ged")
    r = subprocess.run(PY + [os.path.join(d, "tools", "ged_potomci.py"), cesta, "@I2@", out], capture_output=True,
                       text=True, encoding="utf-8", cwd=d)
    ok("ged_potomci: proběhne", r.returncode == 0 and os.path.isfile(out), r.stdout + r.stderr)
    g = open(out, encoding="utf-8").read()
    b = bloky(g)
    i = {k for k, t in b.items() if " INDI" in t.split("\n")[0]}
    pav, ruz = (x_ref(n, bloky(ged)) for n in ("Pavel", "Růžena"))
    ok("ged_potomci: potomci a manželé", {"@I2@", "@I1@", pav, "@I3@", ruz} <= i, i)
    ok("ged_potomci: bez rodičů osoby", "@I4@" not in i and "@I5@" not in i)
    ok("ged_potomci: manželka potomka zůstane", x_ref("Marta", bloky(ged)) in i)
    ok("ged_potomci: osoba bez odkazu na rodinu rodičů", "1 FAMC" not in b["@I2@"], b["@I2@"])
    ok("ged_potomci: platné odkazy",
       all(x in b for x in set(re.findall(r"@[IXFSRU]\d+@", g))), set(re.findall(r"@[IXFSRU]\d+@", g)) - set(b))
    ok("ged_potomci: SUBM a zdroje zůstanou", "@U1@" in b and any(k.startswith("@S") for k in b))
    out2 = os.path.join(d, "pracovni", "bez.ged")
    r = subprocess.run(PY + [os.path.join(d, "tools", "ged_potomci.py"), cesta, "2", out2, "--bez-partnerov"],
                       capture_output=True, text=True, encoding="utf-8", cwd=d)
    b2 = bloky(open(out2, encoding="utf-8").read())
    i2 = {k for k, t in b2.items() if " INDI" in t.split("\n")[0]}
    ok("ged_potomci --bez-partnerov: jen pokrevní (číslo bez @I@)", r.returncode == 0 and "@I3@" not in i2
       and "@I1@" in i2 and pav in i2 and ruz not in i2, (r.stderr, i2))
    ok("ged_potomci --bez-partnerov: rodina bez odkazu na manželku", "1 WIFE @I3@" not in "".join(b2.values()))
    r = subprocess.run(PY + [os.path.join(d, "tools", "ged_potomci.py"), cesta, "@I999@", out2], capture_output=True,
                       text=True, encoding="utf-8", cwd=d)
    ok("ged_potomci: neznámá osoba = chyba", r.returncode != 0 and "999" in r.stderr + r.stdout)


def test_kontrola():
    spatne = OSOBY.replace("RODINY = [", '''RODINY = [
 dict(husb=99, wife=3, deti=[]),
 dict(husb=1, wife="s_neni", deti=["s_marta", 77]),''').replace(
        ' dict(id="s_olga"', ' dict(id="s_marta", k=1, n="Dvojník", t="", sex="X"),\n dict(id="s_olga"')
    d = projekt(spatne)
    r = subprocess.run(PY + [os.path.join(d, "tools", "kontrola.py")], capture_output=True, text=True,
                       encoding="utf-8", cwd=d)
    v = r.stdout + r.stderr
    ok("kontrola: neznámé číslo osoby v RODINY = chyba", "RODINY[1] husb: osoba 99 v P neexistuje" in v, v)
    ok("kontrola: neznámé číslo dítěte", "RODINY[2] deti[1]: osoba 77 v P neexistuje" in v)
    ok("kontrola: neznámé id z SIDE = chyba", "id „s_neni“ není u žádného bočního příbuzného" in v)
    ok("kontrola: duplicitní id v SIDE = chyba", "id „s_marta“ je u více bočních příbuzných (2×)" in v)
    ok("kontrola: sex mimo M/F = upozornění", "sex má být M nebo F, ne 'X'" in v)
    ok("kontrola: chyby končí nenulovým kódem", r.returncode != 0)
    ok("kontrola: platné RODINY bez chyby RODINY",
       "RODINY[" not in subprocess.run(PY + [os.path.join(projekt(), "tools", "kontrola.py")], capture_output=True,
                                       text=True, encoding="utf-8", cwd=d).stdout)


def test_python39():
    for n in ("ged_export.py", "ged_potomci.py", "kontrola.py"):
        zdroj = open(os.path.join(TOOLS, n), encoding="utf-8").read()
        ok(f"{n}: syntaxe", compile(zdroj, n, "exec") is not None)


if __name__ == "__main__":
    test_url()
    test_ciste()
    test_jmena()
    test_side_a_rodiny()
    test_potomci()
    test_kontrola()
    test_python39()
    print(f"\n{sum(vysledky)}/{len(vysledky)} v pořádku")
    sys.exit(0 if all(vysledky) else 1)
