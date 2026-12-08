"""Test ochrany žijúcich na webe: tools/zijuci.py, export_web.py (--ochrana=) a kontrola.py --zijuci.

Z koreňa repozitára:
  python3 -I tests/web/test_zijuci.py skills/ck-pedigree
  (Windows: python -I -X utf8 …)
Funkcie zijuci.py skúša priamo na vymyslených dátach; potom postaví projekt s ukážkovými dátami (novy_projekt.py
--ukazka), spustí len export dát (bez Astra a bez siete) v troch režimoch a s preklepom v nastavení.
"""
import json, os, shutil, subprocess, sys, tempfile

SKILL = os.path.abspath(sys.argv[1])
sys.path.insert(0, os.path.join(SKILL, "tools"))
import zijuci as z   # noqa: E402

PY = [sys.executable, "-I", "-X", "utf8"]
VYSLEDKY = []


def ma(nazev, ok, detail=""):
    ok = bool(ok)
    VYSLEDKY.append(ok)
    print(("OK  " if ok else "CHYBA ") + nazev + ("" if ok else f"\n    {str(detail)[-1500:]}"))


ROK = 2026

# ---------- nastavenie ----------
ma("chýbajúce nastavenie = vypnuta", z.nastavenie({}) == ("vypnuta", None))
ma("„plná“ s dĺžňom = plna", z.nastavenie({"ochrana_zijucich": "plná"}) == ("plna", None))
for zle in ("plnaa", None, 5, ["plna"]):
    ma(f"zlé nastavenie {zle!r} = chyba", z.nastavenie({"ochrana_zijucich": zle})[0] is None)

# ---------- rok narodenia ----------
for text, cak in (("* 1985", [1985]), ("* 3. 5. 2015 Nitra", [2015]), ("* asi 1700–1715", [1715]),
                  ("svedok 1770, × 1781", []), ("(1865–1920)", [1865]), ("(1926)", [])):
    ma(f"roky narodenia „{text}“ = {cak}", z.roky_narodenia(text) == cak, z.roky_narodenia(text))


def jeden(n, t="", rezim="vypnuta", P=None):
    return z.rozbor(P or {1: dict(n="A", y="* 1968")}, [dict(k=1, n=n, t=t)], {"ochrana_zijucich": rezim}, ROK)


ma("dieťa „(* 2015)“ chránené aj pri vypnutej", ("S", 0) in jeden("Ján (* 2015)")["web"])
ma("dieťa, ktoré zomrelo, nie je chránené", not jeden("Mária (* 2012 † 2013)")["web"])
ma("„svedok 2015“ nie je rok narodenia (bez roku → výpis „môže byť dieťa“)",
   not jeden("Jozef (svedok 2015)")["web"] and jeden("Jozef (svedok 2015)")["deti_bez_roku"])
ma("skupina „X (* 1766) a Y (2010)“: rok bez znaku = nejasné", jeden("X (* 1766) a Y (2010)")["nejasne"])
ma("bočný „(* 1990)“ chránený len pri plna", ("S", 0) in jeden("Eva (* 1990)", rezim="plna")["web"]
   and not jeden("Eva (* 1990)", rezim="vyberova")["web"] and not jeden("Eva (* 1990)")["web"])
ma("značka „Žijúci…“ chránená pri vyberova, nie pri vypnuta",
   ("S", 0) in jeden("Karol (* 1950)", "Žijúci – brat.", "vyberova")["web"]
   and not jeden("Karol (* 1950)", "Žijúci – brat.")["web"])
P = {1: dict(n="A", y="* 1968"), 2: dict(n="B", y="1920-2005"), 3: dict(n="C", y="1940", f=["† ?"]),
     4: dict(n="D", y="* 1955", note="Celé údaje – súhlas D, 8. 12. 2026"), 5: dict(n="E", y="1950 † 1990")}
r = z.rozbor(P, [], {"ochrana_zijucich": "plna"}, ROK)
ma("plna: nar. 1968 chránený, „1920-2005“ zomrel, výnimka „Celé údaje“ nie, „1950 † 1990“ nie",
   r["web"] == {("P", 1)}, r["web"])
ma("„† ?“ pri nar. 1940 = nejasné", any(p.startswith("3 ") for p, _ in r["nejasne"]), r["nejasne"])
ma("vypnuta + poznámka „len základné údaje“ = upozornenie",
   z.rozbor({1: dict(n="A", y="* 1968", note="Žijúci – len základné údaje.")}, [], {}, ROK)["znacka_klame"])

# ---------- ocisti_web ----------
P = {1: dict(n="Ján Test", y="* 1980", f=["* 1. 2. 1980 Nitra"], r=["a"], note="Celé údaje – súhlas Ján, 8. 12. 2026"),
     2: dict(n="Otec Test", y="1950–2010", f=["* 1950", "† 2010"], r=["a", "b"]),
     3: dict(n="Mama Test", y="* 1955", f=["* 3. 3. 1955 Levice"], r=["c"], souhrn="Učiteľka.")}
S = [dict(k=1, n="Ema Test (* 5. 6. 2015 Nitra)", t="Dcéra, chodí do školy.", r=["d"]),
     dict(k=1, n="Karol Test (* 1990)", t="Žijúci – brat.", r=["b"])]
docs = [dict(img="f1", osoby=[3]), dict(img="f2", osoby=[2, 3])]
recs = {k: {} for k in "abcd"}
P2, S2, d2, r2, sp = z.ocisti_web(P, S, docs, recs, [], {}, rok=ROK)
ma("vypnuta: dieťa „Ema Test (* 2015)“ bez textu a zápisu, ostatní celí",
   S2[0] == dict(k=1, n="Ema Test (* 2015)", t="", r=[]) and S2[1] is S[1] and P2[3] is P[3], (S2, P2[3]))
ma("vypnuta: zápis len dieťaťa vypadne", sorted(r2) == ["a", "b", "c"], sorted(r2))
P2, S2, d2, r2, sp = z.ocisti_web(P, S, docs, recs, [], {"ochrana_zijucich": "plna"}, rok=ROK)
ma("plna: Mama len meno a rok, bez zhrnutia a zápisov", P2[3] == dict(n="Mama Test", y="* 1955", f=[]), P2[3])
ma("plna: výnimka „Celé údaje – súhlas“ ostáva celá", P2[1] is P[1])
ma("plna: zápisy len chránených (c, d) vypadnú, spoločný (b) ostáva", sorted(r2) == ["a", "b"], sorted(r2))
ma("plna: fotka len s chránenou osobou vypadne, spoločná ostáva",
   [d["img"] for d in d2] == ["f2"] and sp["fotky"] == ["f1"], (d2, sp))
ma("pôvodné dáta sa nemenia", P[3]["souhrn"] == "Učiteľka." and S[0]["t"] and P[3]["r"] == ["c"])
try:
    z.ocisti_web(P, S, docs, recs, [], {"ochrana_zijucich": "plnaa"})
    ma("zlé nastavenie: ocisti_web zlyhá", False)
except ValueError:
    ma("zlé nastavenie: ocisti_web zlyhá", True)

# ---------- výskyty mien vo voľnom texte ----------
tmp = tempfile.mkdtemp(prefix="zijuci_")
os.makedirs(os.path.join(tmp, "data"))
open(os.path.join(tmp, "data", "research_log.md"), "w", encoding="utf-8").write("| 1 | Mama Test, * 3. 3. 1955 |\n")
v = z.vyskyty_mien(tmp, P, S, {("P", 3)}, issues=[("Kto bol otec Mama Test?", "")])
ma("výskyty mena chránenej osoby: denník a ISSUES", v and "data/research_log.md" in v[0][1] and "ISSUES" in v[0][1], v)
shutil.rmtree(tmp, ignore_errors=True)

# ---------- projekt s ukážkovými dátami ----------
tmp = tempfile.mkdtemp(prefix="zijuci_web_")
d = os.path.join(tmp, "projekt")
try:
    subprocess.run(PY + [os.path.join(SKILL, "tools", "novy_projekt.py"), d, "--ukazka"], capture_output=True, check=True)
    web_json = os.path.join(d, "data", "web.json")
    cfg = json.load(open(web_json, encoding="utf-8"))
    site_path = os.path.join(d, "web", "src", "data", "site.json")

    def export(*args):
        r = subprocess.run(PY + [os.path.join(d, "tools", "export_web.py"), *args], capture_output=True, text=True,
                           encoding="utf-8")
        return r, (json.load(open(site_path, encoding="utf-8")) if r.returncode == 0 else None)

    r, bez = export()
    ma("ukážka bez nastavenia: export prebehne", r.returncode == 0, r.stdout + r.stderr)
    json.dump(dict(cfg, ochrana_zijucich="vypnuta"), open(web_json, "w", encoding="utf-8"), ensure_ascii=False)
    r, vyp = export()
    ma("vypnuta = bez nastavenia (osoby, rodiny, zápisy rovnaké)",
       all(bez[k] == vyp[k] for k in ("people", "families", "records", "places", "docs")))
    jeden_ = next(p for p in vyp["people"].values() if p["k"] == 1)
    ma("vypnuta: žijúci s celými faktami", jeden_["facts"] == ["* 1980 Pardubice"], jeden_["facts"])
    r, pln = export("--ochrana=plna")
    chr_ = {p["k"]: p for p in pln["people"].values() if p["k"] in (1, 2, 3)}
    ma("--ochrana=plna: osoby 1–3 bez faktov, len rok", all(p["facts"] == [] and p["y"].startswith("* ") for p in chr_.values())
       and "ochrana žijúcich (plna)" in r.stdout, (chr_, r.stdout))
    ma("--ochrana=plna: zomrelí (4–7) celí", all(p["facts"] for p in pln["people"].values() if 4 <= p["k"] <= 7))
    ma("--ochrana=plna: sobáš rodičov osoby 1 skrytý", all(f["marriage"] == [] for f in pln["families"].values()
                                                          if f["child"] == jeden_["slug"]))
    osoby = os.path.join(d, "data", "osoby.py")
    open(osoby, "a", encoding="utf-8").write('\nSIDE.append(dict(k=1, n="Ema Nováková (* 3. 5. 2015 Pardubice)", '
                                             't="Dcéra Petra.", r=[]))\n')
    r, vyp = export()
    ema = [s for p in vyp["people"].values() for s in p["side"] if s["name"].startswith("Ema")]
    ma("vypnuta: dieťa do 18 rokov len „Meno (* rok)“", ema == [dict(name="Ema Nováková (* 2015)", text="", records=[])], ema)
    json.dump(dict(cfg, ochrana_zijucich="plnaa"), open(web_json, "w", encoding="utf-8"), ensure_ascii=False)
    r, _ = export()
    ma("preklep v nastavení: export sa zastaví", r.returncode != 0 and "ochrana_zijucich" in (r.stdout + r.stderr),
       r.stdout + r.stderr)
    r = subprocess.run(PY + [os.path.join(d, "tools", "kontrola.py"), "--zijuci"], capture_output=True, text=True,
                       encoding="utf-8")
    ma("kontrola --zijuci: preklep = CHYBA", r.returncode == 1 and "ochrana_zijucich" in r.stdout, r.stdout[-800:])
    json.dump(dict(cfg, ochrana_zijucich="plna"), open(web_json, "w", encoding="utf-8"), ensure_ascii=False)
    r = subprocess.run(PY + [os.path.join(d, "tools", "kontrola.py"), "--zijuci"], capture_output=True, text=True,
                       encoding="utf-8")
    ma("kontrola --zijuci: zoznam chránených a dieťa", "chránený: 1 Petr Novák" in r.stdout and "dieťa do 18" in r.stdout,
       r.stdout[-1500:])
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n{sum(VYSLEDKY)}/{len(VYSLEDKY)} v poriadku")
sys.exit(0 if all(VYSLEDKY) else 1)
