#!/usr/bin/env python3
"""Testy pre tools/pripad.py a rozšírenie tools/rozsah.py (ck-pedigree).

Všetky osoby, obce, knihy a odkazy sú VYMYSLENÉ. Každý test si založí vlastný dočasný projekt (kópia nástrojov
pripad.py, rozsah.py, zapis.py, uloha.py) a spúšťa ich ako používateľ: python3 -I tools/… z koreňa projektu.
Nič nesťahuje, nič mimo dočasného priečinka nemení.

Z koreňa repozitára ck-pedigree:
  python3 -I tests/pripad/test_pripad.py skills/ck-pedigree/tools      (Windows: python -I -X utf8 …)
Bez argumentu berie tools/ projektu, v ktorom test leží (lokálny vývoj).
"""
import copy
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

PROJEKT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# cesta k nástrojom: argument (repozitár: skills/ck-pedigree/tools), inak tools/ projektu
TOOLS = (os.path.abspath(sys.argv.pop(1)) if len(sys.argv) > 1 and os.path.isdir(sys.argv[1])
         else os.path.join(PROJEKT, "tools"))
NASTROJE = ("pripad.py", "rozsah.py", "zapis.py", "uloha.py")
PID = "vymyslov-fiktus-40"

OSOBY = '''P = {
    40: dict(n="Thomas Fiktus", y="1680–1735", st="doc", istota=dict(krest="doc", otec="doc", matka="doc"),
             f=["* 1680 Vymyslov", "∞ 10. 7. 1705 Anna Maria"], r=["fikt_krest_tomas_1680", "fikt_snatek_tomas_1705"]),
    80: dict(n="Bartholomaeus Fiktus", st="doc", f=["mäsiar vo Vymyslove"], r=["fikt_krest_tomas_1680"]),
    81: dict(n="Ursula", st="doc", f=["manželka Bartholomaea"], r=["fikt_krest_tomas_1680"]),
}
SIDE = []
LINES = {}
ISSUES = []
HYPOTEZY = []
'''

KARTY = """# Register kandidátov (vymyslený)

## K1 – Otec Thomasa Fiktusa (40), * 1680 Vymyslov
- **Prípad:** vymyslov-fiktus-40
- **Otázka:** Je mäsiar Thomas Fiktus (∞ 1705) synom Bartholomaea a Uršule?
- **Kandidáti:** (a) Thomas * 1680, syn Bartholomaea; (b) Thomas * 1695; (c) Thomas, syn Wenceslaa, † 1746 ako dieťa.
- **Zamietnuté:** (b) vekom, (c) zomrel ako dieťa.
- **Stav:** VYRIEŠENÉ – doc. **Denník:** #10.

## K2 – Úmrtie Thomasa Fiktusa (40)
- **Stav:** otvorené. **Denník:** #20.
"""

SVAZKY = {
    "fikt_1": {"archiv": "Vymyslený archív", "svazek": "Vymyslov N 1670–1720", "url": "https://example.org/fikt_1"},
    "fikt_2": {"archiv": "Vymyslený archív", "svazek": "Vymyslov O 1700–1720", "url": "https://example.org/fikt_2"},
    "fikt_3": {"archiv": "Vymyslený archív", "svazek": "Vymyslov register N", "url": "https://example.org/fikt_3"},
}


def u(uid, rola, meno, citanie="iste", **kw):
    return dict(id=uid, rola=rola, meno=meno, citanie=citanie, **kw)


ZAZNAMY = [
    {"klic": "fikt_snatek_tomas_1705", "svazek": "fikt_2", "snimek": 12, "druh": "O", "datum": "10. 7. 1705",
     "nazev": "Sňatek Thomasa Fiktusa", "shrnuti": "vymyslené", "odkaz": "https://example.org/fikt_2/11",
     "strana": "s. 101",
     "ucastnici": [u("z1", "zenich", "Thomas Bartholomaei Fiktus", citacia="Thomas Bartholomaei Fiktus civis Vymysloviensis"),
                   u("z2", "otec_zenicha", "Bartholomaeus [Fiktus]", citacia="Thomas Bartholomaei Fiktus"),
                   u("z3", "nevesta", "Anna Maria"),
                   u("z4", "otec_nevesty", "Carolus Nescius (?)", "neiste", povolanie="aurifaber")]},
    {"klic": "fikt_krest_tomas_1680", "svazek": "fikt_1", "snimek": 30, "druh": "N",
     "datum": "březen 1680 (deň nečitateľný)", "nazev": "Křest Thomasa", "shrnuti": "vymyslené",
     "odkaz": "https://example.org/fikt_1/29",
     "ucastnici": [u("k1", "dieta", "Thomas"), u("k2", "otec", "Bartholomaeus Fiktus", povolanie="lanio"),
                   u("k3", "matka", "Ursula"), u("k4", "kmotor", "Joannes Fabri")]},
    {"klic": "fikt_krest_jakub_1701", "svazek": "fikt_1", "snimek": 27, "druh": "N", "datum": "5. 7. 1701",
     "nazev": "Křest Jakuba", "shrnuti": "vymyslené", "odkaz": "https://example.org/fikt_1/26",
     "ucastnici": [u("j1", "dieta", "Jacobus"), u("j2", "otec", "Paulus Alienus"), u("j3", "matka", "Anna"),
                   u("j4", "kmotor", "Wenceslaus Fiktus", povolanie="lanio"),
                   u("j5", "kmotra", "Ursula", vztah={"k": "j4", "opis": "matka", "citacia": "mit seiner Mutter Ursula"})]},
    {"klic": "fikt_krest_anna_1709", "svazek": "fikt_1", "snimek": 76, "druh": "N", "datum": "26. 9. 1709",
     "nazev": "Křest Márie Alžbety", "shrnuti": "vymyslené", "odkaz": "https://example.org/fikt_1/75",
     "ucastnici": [u("a1", "dieta", "Maria Elisabeth"), u("a2", "otec", "Thomas Fyktus"), u("a3", "matka", "Anna"),
                   u("a4", "kmotra", "Rosina Fiktusling")]},
    {"klic": "fikt_krest_joannes_1709", "svazek": "fikt_1", "snimek": 76, "druh": "N", "datum": "21. 5. 1709",
     "nazev": "Křest Joannesa", "shrnuti": "vymyslené", "odkaz": "https://example.org/fikt_1/75",
     "ucastnici": [u("b1", "dieta", "Joannes"), u("b2", "otec", "Wenceslaus Fiktus"), u("b3", "matka", "Sophia"),
                   u("b4", "kmotra", "Sophia", vztah={"k": "b2", "opis": "švagriná"})]},
    {"klic": "fikt_umrti_tomas_dite_1746", "svazek": "fikt_1", "snimek": 90, "druh": "Z", "datum": "25. 8. 1746",
     "nazev": "Úmrtí dítěte Thomasa", "shrnuti": "vymyslené", "odkaz": "https://example.org/fikt_1/89",
     "ucastnici": [u("d1", "zomrely", "Thomas Wenceslai Fiktus"), u("d2", "otec", "Wenceslaus [Fiktus]")]},
    {"klic": "fikt_krest_georg_1706", "svazek": "fikt_1", "snimek": 49, "druh": "N", "datum": "17. 11. 1706",
     "nazev": "Křest Andrease (iná rodina)", "shrnuti": "vymyslené", "odkaz": "https://example.org/fikt_1/48",
     "ucastnici": [u("g1", "otec", "Georgius Fictus", obec="Malá Vymyslená"), u("g2", "dieta", "Andreas")]},
    {"klic": "fikt_stary_zapis", "svazek": "fikt_1", "snimek": 5, "druh": "N", "datum": "1672",
     "nazev": "Starý zápis bez účastníkov", "shrnuti": "vymyslené", "odkaz": "https://example.org/fikt_1/4"},
]

ROZSAHY = [
    {"svazok": "fikt_1", "snimky": "URL 25-49 (Snímek 26-50)", "typ": "cele", "kto": "ja", "hladane": "Fiktus",
     "vysledok": "najdene", "dennik": 11},
    {"svazok": "fikt_1", "snimky": "51-55", "typ": "mena", "stlpce": "kmotri", "kto": "ja", "hladane": "kmotor Fiktus",
     "vysledok": "nenajdene", "dennik": 12},
    {"svazok": "fikt_1", "snimky": "57 (pravá)", "typ": "cele", "kto": "ja", "hladane": "Fiktus",
     "vysledok": "nenajdene", "dennik": 13},
    {"svazok": "fikt_1", "snimky": "58-60", "typ": "nahlad", "kto": "ja", "hladane": "Fiktus",
     "vysledok": "nenajdene", "dennik": 14},
    {"svazok": "fikt_2", "snimky": "10-14", "typ": "cele", "kto": "ja", "hladane": "sobáš Thomasa",
     "vysledok": "najdene", "dennik": 15},
]

PRIPAD = {
    "id": PID, "karta": "K1", "osoba": 40,
    "varianty": [["Fiktus", "Fictus", "Fyktus"], ["Thomas", "Tomas", "Tomáš"]],
    "kandidati": [
        {"id": "a", "nazov": "Thomas, syn Bartholomaea a Uršule (* 1680)", "osoba": 40, "varianty": ["Thomas Fyktus"]},
        {"id": "b", "nazov": "Thomas * 1695 (iný otec)", "vylucene": "#10"},
        {"id": "c", "nazov": "Thomas, syn Wenceslaa († 1746 ako dieťa)", "vylucene": "#10"},
        {"id": "wenc", "nazov": "Wenceslaus Fiktus, mäsiar", "typ": "suvisiaca"},
    ],
    "vyskyty": [
        {"zapis": "fikt_snatek_tomas_1705", "ucastnik": "z1", "stav": "potvrdeny", "kandidati": ["a"],
         "dovod": "„Thomas Bartholomaei“ = syn Bartholomaea", "doklad": "#10"},
        {"zapis": "fikt_krest_tomas_1680", "ucastnik": "k1", "stav": "potvrdeny", "kandidati": ["a"],
         "dovod": "jediný Thomas, syn Bartholomaea, 1675–1690", "doklad": "#11"},
        {"zapis": "fikt_krest_anna_1709", "ucastnik": "a2", "stav": "potvrdeny", "kandidati": ["a"],
         "dovod": "mäsiar Thomas × Anna (= nevesta 1705)", "doklad": "#12"},
        {"zapis": "fikt_krest_joannes_1709", "ucastnik": "b2", "stav": "potvrdeny", "kandidati": ["wenc"],
         "dovod": "Wenceslaus × Sophia", "doklad": "#12"},
        {"zapis": "fikt_krest_jakub_1701", "ucastnik": "j4", "stav": "potvrdeny", "kandidati": ["wenc"],
         "dovod": "mäsiar Wenceslaus", "doklad": "#11"},
        {"zapis": "fikt_umrti_tomas_dite_1746", "ucastnik": "d1", "stav": "potvrdeny", "kandidati": ["c"],
         "dovod": "syn Wenceslaa, dieťa", "doklad": "#13"},
        {"pracovny": "w1", "ucastnik": "u1", "stav": "mozny", "kandidati": ["a"], "dovod": "meno a remeslo"},
        {"pracovny": "w2", "ucastnik": "g1", "stav": "nepriradeny", "dovod": "iná rodina"},
        {"zapis": "fikt_krest_georg_1706", "ucastnik": "g1", "stav": "nepriradeny"},
    ],
    "pracovne": [
        {"id": "w1", "druh": "N", "datum": "20. 4. 1716", "svazek": "fikt_1", "snimek": 131, "strana": "s. 257",
         "odkaz": "https://example.org/fikt_1/130", "zdroj": "pracovné poznámky (URL 130 = Snímek 131)",
         "ucastnici": [u("u1", "kmotor", "Thomas Fiktus", povolanie="lanio")]},
        {"id": "w2", "druh": "N", "datum": "1706", "svazek": "fikt_1", "snimek": 49, "poradie": 2,
         "zapis": "fikt_krest_georg_1706", "ucastnici": [u("g1", "otec", "Georgius Fictus", obec="Malá Vymyslená")]},
    ],
    "pokrytie": [
        {"svazek": "fikt_1", "snimky": "26-60", "popis": "krsty 1700–1712"},
        {"svazek": "fikt_1", "snimky": "26-60", "stlpce": ["kmotri"], "popis": "kmotrovstvá"},
        {"svazek": "fikt_3", "popis": "register narodených (rozsah neznámy)"},
    ],
}


def citaj(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def pis(path, text, rezim="w"):
    with open(path, rezim, encoding="utf-8", newline="\n") as f:
        f.write(text)


def zapis_json(path, data):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=1) + "\n")


def nacitaj_rozsah():
    spec = importlib.util.spec_from_file_location("rozsah_test", os.path.join(TOOLS, "rozsah.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Projekt(unittest.TestCase):
    pripad = True        # založiť prípad a účastníkov
    ucastnici = True

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="pripad_test_")
        os.makedirs(os.path.join(self.dir, "tools"))
        os.makedirs(os.path.join(self.dir, "data"))
        for n in NASTROJE:
            shutil.copy(os.path.join(TOOLS, n), os.path.join(self.dir, "tools", n))
        d = os.path.join(self.dir, "data")
        pis(os.path.join(d, "osoby.py"), OSOBY)
        karty = KARTY if self.pripad else KARTY.replace(f"- **Prípad:** {PID}\n", "")
        pis(os.path.join(d, "kandidati.md"), karty)
        zaz = copy.deepcopy(ZAZNAMY)
        if not self.ucastnici:
            for z in zaz:
                z.pop("ucastnici", None)
                z.pop("strana", None)
        zapis_json(os.path.join(d, "zaznamy.json"), zaz)
        zapis_json(os.path.join(d, "svazky.json"), SVAZKY)
        zapis_json(os.path.join(d, "prepisy.json"), {})
        with open(os.path.join(d, "rozsahy.jsonl"), "w", encoding="utf-8") as f:
            for r in ROZSAHY:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        if self.pripad:
            os.makedirs(os.path.join(d, "pripady"))
            zapis_json(os.path.join(d, "pripady", PID + ".json"), PRIPAD)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def run_tool(self, *args):
        r = subprocess.run([sys.executable, "-I", "-X", "utf8"] + list(args), cwd=self.dir, capture_output=True, text=True,
                           encoding="utf-8")
        return r.returncode, r.stdout + r.stderr

    def pripad_uprav(self, f):
        p = os.path.join(self.dir, "data", "pripady", PID + ".json")
        d = json.loads(citaj(p))
        f(d)
        zapis_json(p, d)

    def zaznamy_uprav(self, f):
        p = os.path.join(self.dir, "data", "zaznamy.json")
        d = json.loads(citaj(p))
        f({z["klic"]: z for z in d})
        zapis_json(p, d)

    def otisk(self):
        h = {}
        for kor, _, subory in os.walk(self.dir):
            for s in subory:
                p = os.path.join(kor, s)
                if "__pycache__" not in p:
                    with open(p, "rb") as f:
                        h[p] = hashlib.sha256(f.read()).hexdigest()
        return h


class TestRozsahSnimky(unittest.TestCase):
    def test_rozbor(self):
        m = nacitaj_rozsah()
        pripady = {
            "141-145": (set(range(141, 146)), []),
            "140,142": ({140, 142}, []),
            "URL 26-99 (Snímek 27-100)": (set(range(27, 101)), []),
            "Snímek 383-386 (URL 382-385)": (set(range(383, 387)), []),
            "Snímka 383-386 (URL 382-385)": (set(range(383, 387)), []),     # slovenský zápis = český
            "URL 26-99 (Snímka 27-100)": (set(range(27, 101)), []),
            "snímka 5, Snimka 7": ({5, 7}, []),
            "URL 2-22 (Image 1-21)": (set(range(1, 22)), []),
            "Image 36-39": (set(range(36, 40)), []),
            "4-80 (Image v prehliadači)": (set(range(4, 81)), []),
            "Image 19 (pag. 28), 74–78 (pag. 142–151)": ({19} | set(range(74, 79)), []),
            "146 (pravá), 147": ({147}, ["146 (pravá)"]),
            "20-36 (párne)": (set(), ["20-36 (párne)"]),
            "140-143 (celý film)": (set(), ["140-143 (celý film)"]),
            "URL 373-379": (set(), ["URL 373-379"]),
            "244 (URL)": (set(), ["244 (URL)"]),
            "9506:426; 9507:436-437": (set(), ["9506:426", "9507:436-437"]),
            "": (set(), []),
        }
        for text, (cisla, zle) in pripady.items():
            with self.subTest(text=text):
                self.assertEqual(m.snimky_rozbor(text), (cisla, zle))
                self.assertEqual(m.snimky_mnozina(text), cisla)


class TestStaryProjekt(Projekt):
    pripad = False
    ucastnici = False

    def test_bez_pripadov(self):
        kod, out = self.run_tool("tools/pripad.py", "kontrola")
        self.assertEqual(kod, 0, out)
        self.assertIn("nie je čo kontrolovať", out)
        kod, out = self.run_tool("tools/uloha.py", "40", "rodicia")
        self.assertEqual(kod, 0, out)
        self.assertNotIn("prípad", out)
        self.assertIn("KARTA: ## K1", out)
        kod, out = self.run_tool("tools/rozsah.py", "zostava", "fikt_1", "26", "60")
        self.assertEqual(kod, 0, out)
        self.assertIn("cele     26–50", out)
        self.assertIn("NEURČENÉ   „57 (pravá)“", out)

    def test_chybajuci_pripad(self):
        p = os.path.join(self.dir, "data", "kandidati.md")
        pis(p, "\n## K3 – Iná otázka (40)\n- **Prípad:** neexistuje\n- **Stav:** otvorené.\n", "a")
        kod, out = self.run_tool("tools/pripad.py", "kontrola")
        self.assertEqual(kod, 1, out)
        self.assertIn("odkazuje na prípad „neexistuje“", out)
        kod, out = self.run_tool("tools/uloha.py", "40", "rodicia")
        self.assertIn("⚠ prípad neexistuje: súbor data/pripady/neexistuje.json neexistuje", out)


class TestPripad(Projekt):
    def test_kontrola(self):
        kod, out = self.run_tool("tools/pripad.py", "kontrola")
        self.assertEqual(kod, 0, out)
        self.assertIn("0 chýb", out)
        self.assertIn("evidovaný dvakrát", out)   # w2 = trvalý zápis fikt_krest_georg_1706

    def test_prehlad_rodicia_a_vztahy(self):
        kod, out = self.run_tool("tools/pripad.py", "prehlad", PID)
        self.assertEqual(kod, 0, out)
        self.assertIn("Otec Thomasa Fiktusa (40)", out)
        self.assertIn("VYRIEŠENÉ – doc", out)
        self.assertNotIn("Úmrtie Thomasa Fiktusa", out)          # karta K2 tej istej osoby sa nemieša
        sekcia_a = out.split("### `a`")[1].split("### `")[0]
        riadky = sekcia_a.splitlines()
        otec = [r for r in riadky if r.startswith("- otec:")]
        matka = [r for r in riadky if r.startswith("- matka:")]
        self.assertTrue(any("Bartholomaeus Fiktus" in r and "fikt_krest_tomas_1680" in r for r in otec), otec)
        self.assertTrue(any("Bartholomaeus [Fiktus]" in r and "fikt_snatek_tomas_1705" in r for r in otec), otec)
        self.assertEqual(len(matka), 1, matka)
        self.assertIn("fikt_krest_tomas_1680", matka[0])
        self.assertNotIn("fikt_krest_jakub_1701", "\n".join(matka))  # Uršula je matka kmotra, nie Thomasa ani Jakuba
        self.assertTrue(any(r.startswith("- matku neuvádza: `fikt_snatek_tomas_1705`") for r in riadky))
        self.assertIn("„Ursula“ – matka (k „Wenceslaus Fiktus“): „mit seiner Mutter Ursula“", out)
        self.assertIn("**VYLÚČENÝ**", out)
        self.assertIn("Carolus Nescius (?) × ?", out)            # neistota čítania ostáva

    def test_posun_snimky_a_oprava_odkazu(self):
        kod, out = self.run_tool("tools/pripad.py", "prehlad", PID)
        jakub = [r for r in out.splitlines() if "`fikt_krest_jakub_1701`" in r and r.startswith("|")]
        self.assertTrue(jakub and "sn. 27" in jakub[0] and jakub[0].rstrip(" |").split("|")[7].strip().endswith("/fikt_1/26"),
                        jakub)
        self.zaznamy_uprav(lambda z: z["fikt_krest_jakub_1701"].update(odkaz="https://example.org/oprava/27"))
        kod, out = self.run_tool("tools/pripad.py", "prehlad", PID)
        self.assertIn("https://example.org/oprava/27", out)

    def test_dva_zapisy_na_snimke_a_domacnosti(self):
        kod, out = self.run_tool("tools/pripad.py", "prehlad", PID)
        self.assertIn("`fikt_krest_anna_1709`", out)
        self.assertIn("`fikt_krest_joannes_1709`", out)
        self.assertIn("- Thomas Fyktus × Anna:", out)
        self.assertIn("- Wenceslaus Fiktus × Sophia:", out)
        mena = out.split("**Rovnaké meno vo viacerých zápisoch:**")[1].split("**Domácnosti")[0]
        self.assertNotIn("- sophia:", mena)        # dve Sophie v jednom zápise nie sú „vo viacerých zápisoch“
        self.assertIn("- wenceslaus fiktus:", mena)

    def test_duplicitny_vyskyt_raz(self):
        kod, out = self.run_tool("tools/pripad.py", "prehlad", PID)
        cast = out.split("## Nepriradené výskyty")[1].split("## ")[0]
        self.assertEqual(cast.count("`fikt_krest_georg_1706`"), 1, cast)
        self.assertNotIn("`w2`", out)

    def test_pokrytie(self):
        kod, out = self.run_tool("tools/pripad.py", "prehlad", PID)
        cast = out.split("## Pokrytie")[1]
        self.assertIn("- prečítané celé: 26–50 (#11)", cast)
        self.assertIn("- len vybrané stĺpce: 51–55 (#12)", cast)
        self.assertIn("- **neprečítané: 56–57**", cast)
        self.assertIn("- stĺpec „kmotri“: prečítané: 26–55", cast)
        self.assertIn("- stĺpec „kmotri“: **neprečítané: 56–60**", cast)
        self.assertIn("neurčené: „57 (pravá)“", cast)
        self.assertIn("**pokrytie neurčené**", cast)

    def test_hladaj_varianty(self):
        kod, out = self.run_tool("tools/pripad.py", "hladaj", PID, "Fictus")
        self.assertEqual(kod, 0, out)
        for meno in ("Thomas Fyktus", "Wenceslaus Fiktus", "Georgius Fictus", "Thomas Bartholomaei Fiktus", "Thomas Fiktus"):
            self.assertIn(meno, out)
        self.assertNotIn("Fiktusling", out)
        self.assertEqual(sum(1 for r in out.splitlines() if "Georgius Fictus" in r), 1)
        self.assertIn("mozny: a", out)
        kod, out = self.run_tool("tools/pripad.py", "hladaj", PID, "fiktus", "--rola", "kmotor")
        tab = [r for r in out.splitlines() if r.startswith("| `")]
        self.assertEqual(len(tab), 2, tab)
        kod, out = self.run_tool("tools/pripad.py", "hladaj", PID, "Fictus", "--obec", "mala vymyslena")
        self.assertEqual(len([r for r in out.splitlines() if r.startswith("| `")]), 1, out)

    def test_hladaj_bez_zhody(self):
        kod, out = self.run_tool("tools/pripad.py", "hladaj", PID, "Nikto")
        self.assertEqual(kod, 0, out)
        self.assertIn("bez zhody v evidovaných výskytoch", out)
        self.assertIn("neprečítané: 56–57", out)

    def test_vypis_nemeni_subory(self):
        pred = self.otisk()
        for args in (("prehlad", PID), ("hladaj", PID, "Fiktus"), ("kontrola",), ("kontrola", PID)):
            self.run_tool("tools/pripad.py", *args)
        self.run_tool("tools/uloha.py", "40", "rodicia")
        self.assertEqual(pred, self.otisk())

    def test_uloha_ukaze_pripad(self):
        kod, out = self.run_tool("tools/uloha.py", "40", "rodicia")
        self.assertEqual(kod, 0, out)
        self.assertEqual(out.count(f"prípad: {PID} → python3 -I tools/pripad.py prehlad {PID}"), 1, out)
        self.assertIn("STAV ÚLOHY: VYRIEŠENÁ", out)   # stav sa riadi doterajšími pravidlami
        os.remove(os.path.join(self.dir, "data", "pripady", PID + ".json"))
        kod, out = self.run_tool("tools/uloha.py", "40", "rodicia")
        self.assertIn(f"⚠ prípad {PID}: súbor data/pripady/{PID}.json neexistuje", out)

    def test_chyby_prepojeni(self):
        def zle(d):
            d["vyskyty"][0]["kandidati"] = ["a", "b"]                       # potvrdený s dvoma kandidátmi
            d["vyskyty"][1]["ucastnik"] = "zz"                              # neexistujúci účastník
            d["vyskyty"].append({"zapis": "fikt_krest_anna_1709", "ucastnik": "a2", "stav": "potvrdeny",
                                 "kandidati": ["wenc"], "dovod": "x", "doklad": "#1"})   # konflikt totožnosti
            d["vyskyty"].append({"zapis": "neexistuje_1700", "ucastnik": "x1", "stav": "nepriradeny"})
            d["vyskyty"].append({"zapis": "fikt_krest_tomas_1680", "ucastnik": "k4", "stav": "mozny"})
        self.pripad_uprav(zle)
        kod, out = self.run_tool("tools/pripad.py", "kontrola", PID)
        self.assertEqual(kod, 1, out)
        for text in ("má mať práve jedného kandidáta (má 2)", "účastník „zz“ v zápise nie je", "konflikt totožnosti",
                     "zápis „neexistuje_1700“ v data/zaznamy.json nie je", "potrebuje aspoň jedného kandidáta"):
            self.assertIn(text, out)
        kod, out = self.run_tool("tools/pripad.py", "prehlad", PID)
        self.assertEqual(kod, 2, out)
        self.assertIn("má chyby", out)

    def test_chybne_ucastnici_v_zapise(self):
        def zle(z):
            z["fikt_krest_tomas_1680"]["ucastnici"].append(u("k1", "dieta", "Thomas"))      # opakované id
            z["fikt_krest_tomas_1680"]["ucastnici"].append(u("k9", "farar", "P. Nescius"))   # neplatná rola
            z["fikt_krest_jakub_1701"]["ucastnici"][4]["vztah"]["k"] = "j9"                # vzťah na nikoho
        self.zaznamy_uprav(zle)
        kod, out = self.run_tool("tools/pripad.py", "kontrola")
        self.assertEqual(kod, 1, out)
        for text in ("id sa v zápise opakuje", "neplatná rola „farar“", "neexistujúceho účastníka „j9“"):
            self.assertIn(text, out)

    def test_karta_s_inym_pripadom(self):
        p = os.path.join(self.dir, "data", "kandidati.md")
        t = citaj(p).replace(f"- **Prípad:** {PID}", "- **Prípad:** iny-pripad")
        pis(p, t)
        kod, out = self.run_tool("tools/pripad.py", "kontrola", PID)
        self.assertEqual(kod, 1, out)
        self.assertIn("dve otázky sa nesmú miešať", out)


class TestUcastniciZapis(Projekt):
    def vstup(self, data):
        p = os.path.join(self.dir, "vstup.json")
        zapis_json(p, data)
        return p

    def test_zapis_a_spor(self):
        zp = os.path.join(self.dir, "data", "zaznamy.json")
        pred = citaj(zp)
        nove = {"ucastnici": [u("s1", "dieta", "Michael"), u("s2", "otec", "[nečitateľné]", "neiste"),
                              u("s3", "kmotra", "Eva", vztah={"k": "s2", "opis": "sestra"})], "strana": "s. 3"}
        kod, out = self.run_tool("tools/pripad.py", "ucastnici", "fikt_stary_zapis", self.vstup(nove))
        self.assertEqual(kod, 0, out)
        self.assertIn("pridaní 3", out)
        po = citaj(zp)
        z = {x["klic"]: x for x in json.loads(po)}
        self.assertEqual(z["fikt_stary_zapis"]["strana"], "s. 3")
        self.assertEqual([x["id"] for x in z["fikt_stary_zapis"]["ucastnici"]], ["s1", "s2", "s3"])
        zac = pred.index('"klic": "fikt_stary_zapis"')          # mimo zmeneného zápisu je súbor doslova rovnaký
        self.assertEqual(pred[:zac], po[:zac])
        self.assertTrue(po.endswith("]\n") and "\n  \"klic\"" in po)   # odsadenie 1 ostáva
        kod, out = self.run_tool("tools/pripad.py", "ucastnici", "fikt_stary_zapis", self.vstup(nove))
        self.assertIn("bez zmeny", out)
        self.assertEqual(po, citaj(zp))
        spor = {"ucastnici": [u("s1", "dieta", "Michaela")]}
        kod, out = self.run_tool("tools/pripad.py", "ucastnici", "fikt_stary_zapis", self.vstup(spor))
        self.assertEqual(kod, 2, out)
        self.assertIn("už je zapísaný inak (pole meno)", out)
        self.assertEqual(po, citaj(zp))
        kod, out = self.run_tool("tools/pripad.py", "ucastnici", "fikt_stary_zapis", self.vstup(spor), "--prepis")
        self.assertEqual(kod, 0, out)
        self.assertIn("zmenení 1", out)
        doplnok = [u("s4", "svedok", "Martinus", vztah={"k": "s1", "opis": "otec"})]   # vzťah na skôr zapísaného
        kod, out = self.run_tool("tools/pripad.py", "ucastnici", "fikt_stary_zapis", self.vstup(doplnok))
        self.assertEqual(kod, 0, out)
        self.assertIn("ďalší ponechaní 3", out)

    def test_chybny_vstup(self):
        for data, text in (([u("x1", "farar", "P. Nescius")], "neplatná rola"),
                           ([u("x1", "ina", "Nescius")], "chýba „opis“"),
                           ([{"id": "x1", "rola": "dieta", "citanie": "iste"}], "chýba „meno“"),
                           ({"nieco": 1}, "očakávam zoznam účastníkov")):
            with self.subTest(text=text):
                kod, out = self.run_tool("tools/pripad.py", "ucastnici", "fikt_stary_zapis", self.vstup(data))
                self.assertEqual(kod, 2, out)
                self.assertIn(text, out)
        kod, out = self.run_tool("tools/pripad.py", "ucastnici", "neexistuje", self.vstup([u("x", "dieta", "X")]))
        self.assertEqual(kod, 2, out)
        self.assertIn("v data/zaznamy.json nie je", out)


if __name__ == "__main__":
    unittest.main(verbosity=1)
