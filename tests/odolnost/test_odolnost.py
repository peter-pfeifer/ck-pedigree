"""Odolnosť nástrojov voči zlému vstupu a prerušeniu (audit 008, nízke nálezy D13, D15, P8–P10, P13–P15, P17, S10–S13, S16).

Z koreňa repozitára, Pythonom, ktorý má Pillow:
  <python s Pillow> -I tests/odolnost/test_odolnost.py skills/ck-pedigree
Všetky dáta sú vymyslené, nič nesťahuje (ARON je nahradený podvrhnutou odpoveďou, curl podvrhnutým skriptom).
"""
import json, os, shutil, stat, subprocess, sys, tempfile, time

from PIL import Image

SKILL = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "skills/ck-pedigree")
PY = [sys.executable, "-I", "-X", "utf8"]
V = []


def ma(nazov, ok, detail=""):
    V.append(bool(ok))
    print(("OK  " if ok else "CHYBA ") + nazov + ("" if ok else f"\n    {str(detail)[-1200:]}"))


tmp = os.path.realpath(tempfile.mkdtemp(prefix="odolnost_"))
ENV = dict(os.environ, RODOKMEN_OBRAZKY="pillow", SLUSNE_STAV=os.path.join(tmp, "stav"))


def spust(p, *a, env=None, vstup=None):
    r = subprocess.run(PY + list(a), cwd=p, capture_output=True, text=True, encoding="utf-8", env=env or ENV, input=vstup)
    return r.returncode, r.stdout + r.stderr


def cti(*c):
    with open(os.path.join(*c), encoding="utf-8") as f:
        return f.read()


def pis(text, *c):
    os.makedirs(os.path.dirname(os.path.join(*c)), exist_ok=True)
    with open(os.path.join(*c), "w", encoding="utf-8", newline="\n") as f:
        f.write(text if isinstance(text, str) else json.dumps(text, ensure_ascii=False, indent=1))


try:
    p = os.path.join(tmp, "projekt")
    shutil.copytree(os.path.join(SKILL, "tools"), os.path.join(p, "tools"), ignore=shutil.ignore_patterns("__pycache__"))
    for d in ("data", "pracovni"):
        os.makedirs(os.path.join(p, d))
    Image.new("RGB", (800, 600), "white").save(os.path.join(p, "pracovni", "s.jpg"))

    # P14, P17 – kľúč a oblasť výrezu
    kod, out = spust(p, "tools/vyrez.py", "pracovni/s.jpg", "../../mimo", "0,0,0.5,0.5")
    ma("P14: kľúč s ../ sa odmietne, nič mimo projektu", kod != 0 and "Kľúč" in out and not os.path.exists(os.path.join(tmp, "..", "mimo.jpg"))
       and not os.path.exists(os.path.join(p, "zdroje")), out)
    kod, out = spust(p, "tools/vyrez.py", "pracovni/s.jpg", "a", "0,0,1")
    ma("P17: vyrez.py s tromi číslami → hláška", kod != 0 and "štyri čísla" in out and "Traceback" not in out, out)
    kod, out = spust(p, "tools/overit.py", "pracovni/s.jpg", "0,0,1,1", "--kontrast")
    ma("P17: overit.py bez prefixu → návod", kod != 0 and "Použitie" in out and "Traceback" not in out, out)
    kod, out = spust(p, "tools/overit.py", "pracovni/s.jpg", "0,0,1", "pracovni/o")
    ma("P17: overit.py s tromi číslami → hláška", kod != 0 and "štyri čísla" in out and "Traceback" not in out, out)

    # P15 – poznámka k rámčeku
    spust(p, "tools/vyrez.py", "pracovni/s.jpg", "a", "0,0,0.5,0.5")
    spust(p, "tools/ramecek.py", "a", "0.1,0.1,0.9,0.9", "--pozn", "okraj nečitateľný")
    kod, out = spust(p, "tools/ramecek.py", "a", "0.2,0.2,0.8,0.8")
    z = json.loads(cti(p, "data", "zvyrazneni.json"))["a"]
    ma("P15: nový rámček bez --pozn poznámku nezmaže", kod == 0 and z["note"] == "okraj nečitateľný" and z["boxes"] == [[0.2, 0.2, 0.8, 0.8]]
       and "poznámka zostala" in out and not os.path.exists(os.path.join(p, "data", "zvyrazneni.json.tmp")), (z, out))
    spust(p, "tools/ramecek.py", "a", "0.2,0.2,0.8,0.8", "--pozn", "")
    ma('P15: --pozn "" poznámku zmaže', json.loads(cti(p, "data", "zvyrazneni.json"))["a"]["note"] == "")

    # P13 – zlé typy v zozname výrezov
    dobra = {"klic": "dobra", "snimek": "pracovni/s.jpg"}
    for popis, zla in (("casti ako text", {"klic": "b", "casti": ["pracovni/s.jpg"]}), ("klic číslo", {"klic": 5, "snimek": "pracovni/s.jpg"}),
                       ("kontrast „false“", {"klic": "b", "snimek": "pracovni/s.jpg", "kontrast": "false"}),
                       ("klic s lomkou", {"klic": "../b", "snimek": "pracovni/s.jpg"})):
        pis([dobra, zla], p, "pracovni", "v.json")
        kod, out = spust(p, "tools/vyrez_davka.py", "pracovni/v.json")
        ma(f"P13: {popis} → nič neurobí", kod != 0 and "nič som neurobil" in out and "Traceback" not in out
           and not os.path.exists(os.path.join(p, "vyrezy", "dobra.jpg")), out)

    # P10
    kod, out = spust(p, "tools/folio.py", "14=5r", "14=5r", "5r")
    ma("P10: zopakovaná dvojica nespadne", kod == 0 and "≈ 14" in out, out)

    # D15 – denník, pád kontroly
    denik = "| # | datum |\n|---|---|\n| 1 | krst nenájdený |\n"
    pis(denik, p, "data", "research_log.md")
    kod, out = spust(p, "tools/zapis.py", "dennik-oprava", "1", "nenájdený", "nájdený\n| 2 | x |")
    ma("D15: viacriadkový text denník nerozlomí", kod != 0 and cti(p, "data", "research_log.md") == denik, out)
    pis("P = {'x': dict(n='Ján', st='doc'), 1: dict(n='Eva', st='doc')}\nSIDE = []\n", p, "data", "osoby.py")
    pis([], p, "data", "zaznamy.json")
    kod, out = spust(p, "tools/po_zmene.py", "--bez-webu")
    ma("D15: pád kontroly je v súhrne vidno", kod != 0 and "nedobehol" in out and "TypeError" in out, out)

    # D13 – výskyt dvakrát s iným stavom
    skript = """
import sys; sys.path.insert(0, 'tools')
import pripad
zaz = [dict(klic='z', datum='1800', svazek='s', ucastnici=[dict(id='u1', rola='dieta', meno='Ján')])]
import inspect
f = pripad.over_pripad
def over(v):
    pr = dict(id='x', karta='K1', otazka='?', kandidati=[dict(id='a'), dict(id='b')], vyskyty=v)
    r = f(pr, 'data/pripady/x.json', {'z': zaz[0]}, {}, {'s': {}})
    return [c for c in r[0] if 'iný stav' in c]
n = dict(zapis='z', ucastnik='u1', stav='nepriradeny', kandidati=[])
p = dict(zapis='z', ucastnik='u1', stav='potvrdeny', kandidati=['a'], dovod='x', doklad='y')
print(len(over([n, p])), len(over([n, dict(n)])), len(over([p, dict(p)])))
"""
    kod, out = spust(p, "-c", skript)
    ma("D13: iný stav toho istého výskytu = chyba, rovnaký nie", out.strip().endswith("1 0 0"), out)

    # S11 – zväzok sa doplní, neprepíše
    skript = """
import sys; sys.path.insert(0, 'tools')
import svazky
svazky.zapis('data/svazky.json', sys.argv[1], dict(archiv='A', svazek='Nový názov', popis='P', snimku=20, url='https://x/apu/' + sys.argv[2]), totoznost=sys.argv[2])
"""
    pis({"abcd1234": {"svazek": "Ručný názov", "poznamka": "moja", "snimku": 10, "url": "https://x/apu/abcd1234-1"}}, p, "data", "svazky.json")
    kod, out = spust(p, "-c", skript, "abcd1234", "abcd1234-1")
    d = json.loads(cti(p, "data", "svazky.json"))["abcd1234"]
    ma("S11: ručné polia ostanú, chýbajúce sa doplnia", kod == 0 and d["svazek"] == "Ručný názov" and d["poznamka"] == "moja"
       and d["snimku"] == 20 and d["popis"] == "P" and "nechal" in out, (d, out))
    pred = cti(p, "data", "svazky.json")
    kod, out = spust(p, "-c", skript, "abcd1234", "abcd1234-2")
    ma("S11: iný zväzok s rovnakým kľúčom → odmietne", kod != 0 and "inému zväzku" in out and cti(p, "data", "svazky.json") == pred, out)

    # S10, S16 – ARON
    skript = """
import sys, json; sys.path.insert(0, 'tools')
import aron_img as a
odp = ['<html>údržba</html>', json.dumps(dict(id='i', name='F: kniha'))]
a.get = lambda u, **k: odp.pop(0)
try: a.volume('i')
except ValueError: print('CHYBA ALE NEULOZENE')
print(a.volume('i')['name'], len(odp))
open(a.CACHE + '/i.json', 'w').write('<html>')
odp.append(json.dumps(dict(id='i', name='F: znova')))
print(a.volume('i')['name'], a.volume('i')['name'])
"""
    kod, out = spust(p, "-c", skript)
    ma("S10: stránka údržby sa neuloží, poškodený popis sa stiahne znova",
       "NEULOZENE\nF: kniha 0\nF: znova F: znova" in out, out)
    for a in (("link",), ("12", "0", "v.jpg", "0,0,1"), ("dvanast",)):
        kod, out = spust(p, "-c", "import sys; sys.path.insert(0,'tools'); import aron_img as a\n"
                         "a.get=lambda *x,**k: print('DOPYT')\na.main()", "neznamy-zvazok", *a)
        ma(f"S16: aron_img.py … {' '.join(a)} → hláška bez dopytu", kod != 0 and "DOPYT" not in out and "Traceback" not in out, out)

    # S12, S13 – brzda
    S = os.path.join(p, "tools", "slusne.py")
    fake, log = os.path.join(tmp, "fakecurl"), os.path.join(tmp, "log")
    pis(f"""#!{sys.executable}
import sys
a = sys.argv[1:]
if a == ['--version']: print('curl 8.5.0'); sys.exit()
open({log!r}, 'a').write(repr(a) + chr(10))
w = a[a.index('-w') + 1] if '-w' in a else ''
o, _, e = w.partition('%{{stderr}}')
sys.stdout.write(o.replace('%{{http_code}}', '200'))
sys.stderr.write(e.replace('%{{http_code}}', '200').replace('%{{url_effective}}', 'https://x.example.org/').replace('%{{redirect_url}}', ''))
""", fake)
    os.chmod(fake, os.stat(fake).st_mode | stat.S_IXUSR)
    E = dict(ENV, SLUSNE_CURL=fake)
    for a in (("-K", "adresy.txt"), ("-sK", "adresy.txt"), ("--config=adresy.txt",), ("https://x.example.org/a", "--next", "-s")):
        kod, out = spust(p, S, "curl", *a, env=E)
        ma(f"S12: curl {a[0]} {a[1] if len(a) > 1 else ''} sa odmietne", kod == 2 and not os.path.exists(log), out)
    kod, out = spust(p, S, "curl", "-oimg", "https://x.example.org/a[1-200].jpg", env=E)
    ma("S12: -oimg nevypne kontrolu rozsahu", kod == 2 and not os.path.exists(log), out)
    kod, out = spust(p, S, "curl", "-sw", "KOD %{http_code}", "https://x.example.org/a", env=E)
    ma("S12: zlúčené -sw: výstup používateľa ostane", kod == 0 and "KOD 200" in out and "@@slusne" not in out, out)

    st = os.path.join(tmp, "stav")
    subor = next(f for f in os.listdir(st) if f.endswith(".json") and "example" in f)
    for popis, text in (("zoznam", "[]"), ("useknutý", '{"stop": 99')):
        pis(text, st, subor)
        os.path.exists(log) and os.remove(log)
        kod, out = spust(p, S, "curl", "-s", "https://x.example.org/a", env=E)
        ma(f"S13: poškodený stav ({popis}) → stopka, nie pád", kod == 3 and "Traceback" not in out and not os.path.exists(log), out)
    kod, out = spust(p, S, "odblokuj", "https://x.example.org/nieco", env=E)
    ma("S13: odblokuj berie aj adresu", kod == 0 and "odblokované" in out, out)
    kod, out = spust(p, S, "odblokuj", "https://iny.example.net/", env=E)
    ma("S13: odblokuj povie, že nebolo čo", "nie je zastavený" in out, out)
    pis("[]", st, subor)
    stare = time.time() - 3600
    os.utime(os.path.join(st, subor), (stare, stare))
    kod, out = spust(p, S, "curl", "-s", "https://x.example.org/a", env=E)
    ma("S13: po pol hodine poškodený stav už nebráni", kod == 0, out)
    pis("import sys; print('BEZI', sys.argv[1:])", p, "pracovni", "x.py")
    kod, out = spust(p, S, "python3", "-I", "-u", "-X", "utf8", "pracovni/x.py", "-u", env=E)
    ma("S13: slusne.py python3 -u -X utf8 skript", kod == 0 and "BEZI ['-u']" in out, out)

    # P8, P9 – aktualizácia projektu
    k = os.path.join(tmp, "skill")
    shutil.copytree(SKILL, k, ignore=shutil.ignore_patterns("node_modules", "__pycache__"))
    q = os.path.join(tmp, "p2")
    N = os.path.join(k, "tools", "novy_projekt.py")
    spust(tmp, N, q)
    moj = cti(q, "tools", "folio.py") + "\n# moja úprava\n"
    pis(moj, q, "tools", "folio.py")
    pis("# zmena šablóny\n" + cti(k, "tools", "folio.py"), k, "tools", "folio.py")
    pis('{"permissions": {"deny": null}}', q, ".claude", "settings.json")
    os.remove(os.path.join(q, ".skill_verze"))
    kod, out = spust(tmp, N, q)
    zal = [os.path.join(q, "pracovni", d, "puvodni", "tools", "folio.py") for d in os.listdir(os.path.join(q, "pracovni"))]
    zal = [f for f in zal if os.path.exists(f)]
    novy = cti(q, "tools", "folio.py")
    if shutil.which("git"):
        ma("P8: zlúčený súbor má pôvodnú verziu v zálohe", "# moja úprava" in novy and "# zmena šablóny" in novy
           and len(zal) == 1 and cti(zal[0]) == moj and "Zlúčené" in out, (zal, out))
    ma("P9: zlý settings.json → POZOR, aktualizácia dobehne", kod == 0 and "neočakávaný tvar" in out
       and os.path.exists(os.path.join(q, ".skill_verze")) and cti(q, ".claude", "settings.json") == '{"permissions": {"deny": null}}', out)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n{sum(V)} z {len(V)} v poriadku")
sys.exit(0 if all(V) else 1)
