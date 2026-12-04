#!/usr/bin/env python3
"""Testy pre tools/udalosti.py (ck-pedigree – historické udalosti na stránke osoby).

Všetky osoby, obce a udalosti sú VYMYSLENÉ. Testy, ktoré spúšťajú nástroj, si založia vlastný dočasný projekt
(data/historicke_udalosti.md, data/mista.json, web/src/data/site.json) a nič mimo neho nemenia.

Z koreňa projektu:            python3 -I testy/udalosti/test_udalosti.py          (Windows: python -I -X utf8 …)
Z repozitára ck-pedigree:     python3 -I tests/udalosti/test_udalosti.py skills/ck-pedigree/tools
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

PROJEKT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOLS = (os.path.abspath(sys.argv.pop(1)) if len(sys.argv) > 1 and os.path.isdir(sys.argv[1])
         else os.path.join(PROJEKT, "tools"))
_spec = importlib.util.spec_from_file_location("udalosti", os.path.join(TOOLS, "udalosti.py"))
U = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(U)

TERAZ = 2026

UDALOSTI = """---
title: Vymyslené udalosti
---

# Vymyslené udalosti

Úvodný text, ktorý sa pri doplnení ID nesmie zmeniť.

| ID | Od | Do | Udalosť | Dôležitosť | Krajiny | Kategória | Popis |
|---|---:|---:|---|:---:|---|---|---|
| 1601-storocie | 1601 | 1700 | Vymyslené storočie | 2 | EU | spoločnosť | Celé storočie. |
| 1700-velka-fiktivna-vojna | 1700 | 1710 | Veľká fiktívna vojna | 1 |  | vojna | Vymyslený konflikt. |
| 1750-parny-vymysel | 1750 | 1850 | Parný vymysel | 2 |  | technika | Vymyslený proces. |
| 1801-cesky-snem | 1801 | 1801 | **Český snem** [3] | 1 | CZ | právo | Len pre české krajiny. |
| 1801-uhorsky-snem | 1801 | 1801 | Uhorský snem | 2 | HU | právo | Len pre Uhorsko. |
| 1802-kometa | 1802 | 1802 | Kométa nad svetom | 2 |  | veda | Vymyslená kométa. |
| 1930-uhorska-reforma | 1930 | 1930 | Vymyslená maďarská reforma | 1 | HU | právo | Po roku 1920 len Maďarsko. |
| 1950-fiktivna-dohoda | 1950 | 1950 | Vymyslená európska dohoda | 1 | EU | štát | Pre všetkých. |

## Zdroje

- vymyslený zdroj
"""


def osoba(k, slug, **kw):
    p = dict(k=k, slug=slug, name=kw.pop("name", slug), y="", top=[], note="", sex="M", child=None, children=[])
    p.update(kw)
    return p


class RokyZivota(unittest.TestCase):
    def r(self, y):
        return U.rozober_y(y)

    def test_vzory_pola_y(self):
        self.assertEqual((self.r("* 1865")["b"], self.r("* 1865")["d"]), (1865, None))
        r = self.r("1745–1813")
        self.assertEqual((r["b"], r["d"], r["b_asi"]), (1745, 1813, False))
        r = self.r("asi 1720–1785")
        self.assertEqual((r["b"], r["d"], r["b_asi"]), (1720, 1785, True))
        r = self.r("† před 1743")
        self.assertEqual((r["b"], r["d"], r["d_pred"]), (None, 1743, True))
        r = self.r("† po 1695")
        self.assertEqual((r["d"], r["doklady"]), (None, [1695]))
        self.assertEqual(self.r("× 1784")["sobase"], [1784])
        self.assertEqual(self.r("1785")["doklady"], [1785])                   # samotný rok = zmienka, nie narodenie
        self.assertEqual(self.r("děti 1663–1672")["doklady"], [1663, 1672])
        r = self.r("asi 1801–?")
        self.assertEqual((r["b"], r["d"]), (1801, None))
        r = self.r("* 1726 – před 1783")
        self.assertEqual((r["b"], r["d"], r["d_pred"]), (1726, 1783, True))
        r = self.r("× 1819, žije 1837")
        self.assertEqual((r["sobase"], r["doklady"]), ([1819], [1837]))
        r = self.r("† 1739/40")
        self.assertEqual((r["d"], r["d_asi"]), (1739, True))
        r = self.r("1790 (?) – 1840")
        self.assertEqual((r["b"], r["d"], r["b_asi"]), (1790, 1840, True))

    def test_slovenske_aj_ceske_tvary(self):
        # dáta sú zmiešané: staré zápisy po česky, nové po slovensky – obe sa čítajú rovnako
        for pred in ("před", "pred"):
            r = self.r(f"† {pred} 1743")
            self.assertEqual((r["b"], r["d"], r["d_pred"]), (None, 1743, True), pred)
            r = self.r(f"* 1726 – {pred} 1783")
            self.assertEqual((r["b"], r["d"], r["d_pred"]), (1726, 1783, True), pred)
        for top in (["pokřtěn 3. 4. 1801 Vymyslov", "pohřben před 10. 8. 1870"],
                    ["pokrstený 3. 4. 1801 Vymyslov", "pochovaný pred 10. 8. 1870"]):
            r = U.rozober(osoba(1, "a", top=top))
            self.assertEqual((r["b"], r["d"], r["d_pred"]), (1801, 1870, True), top)
        for note in ("Žijící – údaje jen základní.", "Žijúca osoba – údaje len základné.", "Žijúci"):
            z = U.zivot(osoba(1, "a", y="* 1980", note=note), {}, TERAZ)
            self.assertEqual((z["do"], z["text"]), (TERAZ, "1980 – dnes"), note)
        m = U.milniky(osoba(1, "a", sex="F", top=["pokrstená 3. 4. 1801 Vymyslov", "pochovaná 10. 8. 1870"]))
        self.assertEqual([x["m"] for x in m], ["pokrstená", "pochovaná"])

    def test_horna_cast_doplni_chybajuce(self):
        p = osoba(1, "a", top=["* 3. 4. 1801 Vymyslov č. 5", "× 1. 2. 1825 Vymyslov", "† před 10. 8. 1870"])
        r = U.rozober(p)
        self.assertEqual((r["b"], r["sobase"], r["d"], r["d_pred"]), (1801, [1825], 1870, True))

    def test_oba_roky_zname(self):
        z = U.zivot(osoba(1, "a", y="1745–1813"), {}, TERAZ)
        self.assertEqual((z["od"], z["do"], z["zaklad"], z["text"], z["poznamka"]), (1745, 1813, "znamy", "1745 – 1813", ""))

    def test_len_narodenie_80_rokov(self):
        z = U.zivot(osoba(1, "a", y="* 1801"), {}, TERAZ)
        self.assertEqual((z["od"], z["do"], z["text"]), (1801, 1881, "1801 – asi 1881"))
        self.assertIn("Rok úmrtia nepoznáme", z["poznamka"])

    def test_dlhsi_doklad_predlzi_odhad(self):
        z = U.zivot(osoba(1, "a", y="* 1801", top=["× 1. 2. 1890 Vymyslov"]), {}, TERAZ)
        self.assertEqual(z["do"], 1890)

    def test_odhad_najviac_po_dnesok(self):
        z = U.zivot(osoba(1, "a", y="* 1980"), {}, TERAZ)
        self.assertEqual(z["do"], TERAZ)

    def test_zijuca_osoba(self):
        z = U.zivot(osoba(1, "a", y="* 1980", note="Žijící – údaje jen základní."), {}, TERAZ)
        self.assertEqual((z["do"], z["text"], z["poznamka"]), (TERAZ, "1980 – dnes", ""))

    def test_len_umrtie(self):
        z = U.zivot(osoba(1, "a", y="† 1813", sex="F"), {}, TERAZ)
        self.assertEqual((z["od"], z["do"], z["zaklad"]), (1733, 1813, "bez_narodenia"))
        self.assertEqual(z["poznamka"], "Rok narodenia nepoznáme, rátame s 80 rokmi života.")

    def test_zomrel_pred(self):
        z = U.zivot(osoba(1, "a", y="* 1754 – před 1829"), {}, TERAZ)
        self.assertEqual((z["do"], z["text"]), (1829, "1754 – pred 1829"))
        z = U.zivot(osoba(1, "a", y="* 1700 – před 1829"), {}, TERAZ)     # 80 rokov skončí skôr ako hranica
        self.assertEqual((z["do"], z["text"]), (1780, "1700 – asi 1780"))
        self.assertIn("zomrel pred rokom 1829", z["poznamka"])

    def test_odhad_podla_dietata(self):
        people = {"syn": osoba(2, "syn", name="Jakub Vymyslený", y="* 1790"),
                  "otec": osoba(4, "otec", child="syn", children=["syn"])}
        z = U.zivot(people["otec"], people, TERAZ)
        self.assertEqual((z["od"], z["do"], z["zaklad"], z["text"]), (1760, 1840, "dieta", "asi 1760 – asi 1840"))
        self.assertIn("syna (Jakub Vymyslený, 1790)", z["poznamka"])

    def test_odhad_matky_20_rokov_pred_dietatom(self):
        people = {"syn": osoba(2, "syn", name="Jakub Vymyslený", y="* 1790"),
                  "matka": osoba(5, "matka", sex="F", child="syn", children=["syn"])}
        z = U.zivot(people["matka"], people, TERAZ)
        self.assertEqual((z["od"], z["zaklad"]), (1770, "dieta"))
        self.assertIn("asi 20 rokov pred narodením syna (Jakub Vymyslený, 1790)", z["poznamka"])

    def test_skore_umrtie_po_narodeni_dietata(self):
        # 0.14.0: úmrtie − 80 rokov (1715) vyhralo nad dieťaťom a otec mal pri narodení syna 75 rokov
        people = {"syn": osoba(2, "syn", y="* 1790"), "otec": osoba(4, "otec", y="† 1795", child="syn", children=["syn"])}
        z = U.zivot(people["otec"], people, TERAZ)
        self.assertEqual((z["od"], z["do"], z["zaklad"], z["text"]), (1760, 1795, "dieta", "asi 1760 – 1795"))
        people["otec"]["sex"] = "F"
        self.assertEqual(U.zivot(people["otec"], people, TERAZ)["od"], 1770)

    def test_najstarsie_dieta(self):
        # dvaja synovia v línii (opakovaný predok): od mladšieho by matka mala pri staršom synovi 5 rokov
        people = {"s1": osoba(2, "s1", name="Starší", y="* 1780"), "s2": osoba(2, "s2", name="Mladší", y="* 1795"),
                  "otec": osoba(4, "otec", children=["s1", "s2"]), "matka": osoba(5, "matka", sex="F", children=["s2", "s1"])}
        z = U.zivot(people["otec"], people, TERAZ)
        self.assertEqual((z["od"], z["zaklad_osoba"]), (1750, "s1"))
        self.assertIn("asi 30 rokov pred narodením najstaršieho syna (Starší, 1780)", z["poznamka"])
        self.assertEqual(U.zivot(people["matka"], people, TERAZ)["od"], 1760)

    def test_sobas_je_horna_hranica_odhadu_z_dietata(self):
        # sobáš 1750 – narodiť sa až 1765 (dieťa 1795 − 30) by nebolo možné
        people = {"syn": osoba(2, "syn", y="* 1795"), "otec": osoba(4, "otec", y="× 1750", child="syn", children=["syn"])}
        z = U.zivot(people["otec"], people, TERAZ)
        self.assertEqual((z["od"], z["zaklad"]), (1725, "sobas"))

    def test_odhad_podla_sobasa_a_najstarsieho_dokladu(self):
        z = U.zivot(osoba(1, "a", y="× 1784"), {}, TERAZ)
        self.assertEqual((z["od"], z["zaklad"]), (1759, "sobas"))
        z = U.zivot(osoba(1, "a", y="děti 1663–1672"), {}, TERAZ)
        self.assertEqual((z["od"], z["do"], z["zaklad"]), (1638, 1718, "zmienka"))

    def test_bez_akehokolvek_roku(self):
        people = {"syn": osoba(2, "syn"), "otec": osoba(4, "otec", child="syn")}
        self.assertIsNone(U.zivot(people["otec"], people, TERAZ))

    def test_vek(self):
        z = dict(od=1800, od_odhad=False, od_asi=False)
        self.assertEqual(U.vek_text(1790, z), "od narodenia")
        self.assertEqual(U.vek_text(1800, z), "v roku narodenia")
        self.assertEqual(U.vek_text(1801, z), "1 rok")
        self.assertEqual(U.vek_text(1803, z), "3 roky")
        self.assertEqual(U.vek_text(1849, z), "49 rokov")
        self.assertEqual(U.vek_text(1812, dict(od=1800, od_odhad=True, od_asi=False)), "asi 12 rokov")

    def test_vek_pri_milniku(self):
        p = osoba(1, "a", top=["* 1. 6. 1690 Vymyslov"])
        z = dict(od=1690, od_odhad=False, od_asi=False)
        self.assertEqual(U.vek_milnika(dict(rok=1715, text="3. 3. 1715 Vymyslov", _druh="dieta"), z, p), "24 rokov")
        self.assertEqual(U.vek_milnika(dict(rok=1715, text="1. 6. 1715", _druh="umrtie"), z, p), "25 rokov")
        self.assertEqual(U.vek_milnika(dict(rok=1690, text="9. 9. 1690", _druh="umrtie"), z, p), "menej ako rok")
        self.assertEqual(U.vek_milnika(dict(rok=1715, text="1715", _druh="sobas"), z, p), "25 rokov")  # len rok
        self.assertIsNone(U.vek_milnika(dict(rok=1690, text="1. 6. 1690", _druh="narodenie"), z, p))
        self.assertIsNone(U.vek_milnika(dict(rok=1690, text="3. 6. 1690", _druh="krst"), z, p))
        odhad = dict(od=1760, od_odhad=True, od_asi=False)
        self.assertEqual(U.vek_milnika(dict(rok=1790, text="3. 3. 1790", _druh="dieta"), odhad, osoba(4, "o")),
                         "asi 30 rokov")


class Krajiny(unittest.TestCase):
    def e(self, od, krajiny):
        return dict(od=od, krajiny=krajiny)

    def test_filter(self):
        self.assertTrue(U.relevantna(self.e(1801, ["CZ"]), {"CZ"}))
        self.assertFalse(U.relevantna(self.e(1801, ["HU"]), {"CZ"}))
        self.assertTrue(U.relevantna(self.e(1801, ["HU"]), {"SK"}))     # Slovensko pred 1920 = Uhorsko
        self.assertFalse(U.relevantna(self.e(1930, ["HU"]), {"SK"}))
        self.assertTrue(U.relevantna(self.e(1930, ["EU"]), {"SK"}))
        self.assertTrue(U.relevantna(self.e(1930, []), {"SK"}))
        self.assertTrue(U.relevantna(self.e(1930, ["HU"]), set()))      # osoba bez miesta vidí všetko

    def test_krajina_miesta_aj_podla_suradnic(self):
        mista = {"Vymyslov": dict(osm="Vymyslov, okres Fikt, Česko", lat=49.0, lon=15.0),
                 "Fiktovce": dict(dotaz="Fiktovce, Slovensko", lat=48.5, lon=18.0),
                 "Huta pri Vymyslove": dict(dotaz="sklárska huť – presné miesto neisté", lat=49.05, lon=15.05)}
        self.assertEqual(U.krajiny_miest(mista), {"Vymyslov": "CZ", "Fiktovce": "SK", "Huta pri Vymyslove": "CZ"})


class Subor(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="udalosti_test_")
        os.makedirs(os.path.join(self.tmp, "data"))
        self.cesta = os.path.join(self.tmp, "data", "historicke_udalosti.md")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def subor(self, text):
        with open(self.cesta, "w", encoding="utf-8") as fh:
            fh.write(text)
        return U.nacitaj_subor(self.tmp)

    def test_citanie(self):
        s = self.subor(UDALOSTI)
        e = {x["id"]: x for x in s.udalosti}
        self.assertEqual(len(s.udalosti), 8)
        self.assertTrue(all(not x["chyby"] for x in s.udalosti), [x["chyby"] for x in s.udalosti])
        self.assertEqual((e["1601-storocie"]["od"], e["1601-storocie"]["do"], e["1601-storocie"]["dolezitost"]), (1601, 1700, 2))
        self.assertEqual(e["1801-cesky-snem"]["nazov"], "Český snem")   # bez ** a odkazu [3]
        self.assertEqual(e["1801-cesky-snem"]["krajiny"], ["CZ"])
        self.assertEqual(e["1700-velka-fiktivna-vojna"]["krajiny"], [])

    def test_stare_nazvy_stlpcov(self):
        s = self.subor("| ID | Rok / obdobie | Udalosť | Relevancia | Priorita |\n|---|---|---|---|---|\n"
                       "| a | 1914–1918 | Vojna | EU | 1 |\n| b | 16. storočie | Storočie | CZ | 2 |\n")
        self.assertEqual([(x["od"], x["do"], x["dolezitost"], x["krajiny"]) for x in s.udalosti],
                         [(1914, 1918, 1, ["EU"]), (1501, 1600, 2, ["CZ"])])

    def test_chyby_v_riadkoch(self):
        s = self.subor("| ID | Od | Do | Udalosť | Dôležitosť | Krajiny |\n|---|---|---|---|---|---|\n"
                       "| x1 | 1820 | 1810 | Obrátený | 1 | CZ |\n| x2 | niekedy |  | Bez roku | 1 | CZ |\n"
                       "| x3 | 1800 | 1800 | Dôležitosť 3 | 3 | CZ |\n| x4 | 1800 | 1800 | Zlý kód | 2 | XX |\n"
                       "| x5 | 1800 | 1800 | Málo stĺpcov | 2 |\n")
        chyby = [c for e in s.udalosti for c in e["chyby"]]
        self.assertEqual(len(chyby), 5, chyby)
        self.assertEqual(U.platne_udalosti(s), [])
        s = self.subor("| ID | Od | Do | Udalosť |\n|---|---|---|---|\n| a | 1800 | 1800 | Bez dôležitosti |\n")
        self.assertIn("tabuľka nemá stĺpec „Dôležitosť“", s.chyby)

    def test_doplnenie_id_nemeni_zvysok_suboru(self):
        text = UDALOSTI.replace("| 1750-parny-vymysel |", "|  |").replace("| 1802-kometa |", "|  |")
        s = self.subor(text)
        pouzite = {e["id"] for e in s.udalosti if e["id"]}
        s.dopln_id({e["riadok"] - 1: U.navrhni_id(e, pouzite) for e in s.udalosti if not e["id"]})
        with open(self.cesta, encoding="utf-8") as fh:
            nove = fh.read()
        self.assertEqual([l for l in nove.split("\n") if not l.startswith("|")],
                         [l for l in text.split("\n") if not l.startswith("|")])
        ids = [e["id"] for e in U.nacitaj_subor(self.tmp).udalosti]
        self.assertIn("1750-parny-vymysel", ids)
        self.assertIn("1802-kometa-nad-svetom", ids)

    def test_chybajuci_stlpec_id(self):
        riadky = []
        for l in UDALOSTI.split("\n"):
            if l.startswith("|"):
                l = "|" + "|".join(l.strip()[1:-1].split("|")[1:]) + "|"
            riadky.append(l)
        s = self.subor("\n".join(riadky))
        pouzite = set()
        s.dopln_id({e["riadok"] - 1: U.navrhni_id(e, pouzite) for e in s.udalosti})
        self.assertEqual(U.nacitaj_subor(self.tmp).udalosti[1]["id"], "1700-velka-fiktivna-vojna")

    def test_mozne_duplicity(self):
        s = self.subor(UDALOSTI + "")
        udalosti = s.udalosti + [dict(s.udalosti[1], riadok=99, nazov="Veľká fiktívna vojna (druhý zápis)")]
        pary = U.mozne_duplicity(udalosti)
        self.assertEqual([(a["riadok"], b["riadok"]) for a, b in pary], [(s.udalosti[1]["riadok"], 99)])
        self.assertEqual(U.mozne_duplicity(s.udalosti), [])   # český a uhorský snem 1801 nie sú tá istá udalosť


class VyberAWeb(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="udalosti_web_")
        os.makedirs(os.path.join(self.tmp, "web", "src", "data"))
        os.makedirs(os.path.join(self.tmp, "data"))
        with open(os.path.join(self.tmp, "data", "historicke_udalosti.md"), "w", encoding="utf-8") as fh:
            fh.write(UDALOSTI)
        people = {
            "ceska": osoba(2, "ceska", name="Anna Vymyslená", y="1690–1805", sex="F", child="dcera", children=["dcera"],
                           top=["* 1. 1. 1690 Vymyslov", "× 5. 5. 1712 Vymyslov", "† 2. 2. 1805 Vymyslov"]),
            "dcera": osoba(1, "dcera", name="Mária Vymyslená", y="1715–1790", sex="F", top=["* 3. 3. 1715 Vymyslov č. 7"]),
            "uhorsky": osoba(3, "uhorsky", name="Ján Fiktívny", y="1780–1850", top=["* 1780 Fiktovce"]),
            "slovak1930": osoba(4, "slovak1930", name="Juraj Fiktívny", y="1900–1960"),
            "nikto": osoba(5, "nikto", name="Neznámy"),
        }
        site = dict(people=people, places=[
            dict(name="Vymyslov", lines=[dict(k=8, people=["ceska"])]),
            dict(name="Fiktovce", lines=[dict(k=9, people=["uhorsky", "slovak1930"])])])
        mista = {"Vymyslov": dict(osm="Vymyslov, Česko", lat=49.0, lon=15.0),
                 "Fiktovce": dict(osm="Fiktovce, Slovensko", lat=48.5, lon=18.0)}
        with open(os.path.join(self.tmp, "web", "src", "data", "site.json"), "w", encoding="utf-8") as fh:
            json.dump(site, fh, ensure_ascii=False)
        with open(os.path.join(self.tmp, "data", "mista.json"), "w", encoding="utf-8") as fh:
            json.dump(mista, fh, ensure_ascii=False)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def spusti(self, *args):
        return subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(TOOLS, "udalosti.py"), *args,
                               "--projekt", self.tmp], capture_output=True, text=True, encoding="utf-8")

    def test_vyber_pre_osoby(self):
        out, _, bez = U.vypocitaj(self.tmp, teraz=TERAZ)
        o = out["osoby"]
        self.assertEqual(bez, ["nikto"])
        ceska = [x.get("id") or x["m"] for x in o["ceska"]["polozky"]]
        # všetky udalosti počas života v jednom zozname podľa roku, s míľnikmi; uhorský snem nie (CZ)
        self.assertEqual(ceska, ["1601-storocie", "narodila sa", "1700-velka-fiktivna-vojna", "sobáš",
                                 "narodila sa dcéra", "1750-parny-vymysel", "1801-cesky-snem", "1802-kometa", "zomrela"])
        dcera = o["ceska"]["polozky"][4]                         # len dieťa v línii, s odkazom a dátumom z jeho stránky
        self.assertEqual((dcera["rok"], dcera["slug"], dcera["meno"], dcera["text"]),
                         (1715, "dcera", "Mária Vymyslená", "3. 3. 1715 Vymyslov č. 7"))
        self.assertFalse(any(x.get("slug") for x in o["dcera"]["polozky"]))   # dcéra nemá dieťa v línii
        self.assertEqual(o["ceska"]["pocty"], {"1": 2, "2": 3})
        self.assertEqual(o["ceska"]["polozky"][2]["vek"], "10 rokov")
        self.assertEqual(o["ceska"]["polozky"][0]["vek"], "od narodenia")
        # vek osoby pri jej míľnikoch (sobáš, narodenie dieťaťa, úmrtie), pri vlastnom narodení nie
        vek = {x["m"]: x.get("vek") for x in o["ceska"]["polozky"] if "m" in x}
        self.assertEqual(vek, {"narodila sa": None, "sobáš": "22 rokov", "narodila sa dcéra": "25 rokov",
                               "zomrela": "115 rokov"})
        self.assertFalse(any("_druh" in x for x in o["ceska"]["polozky"]))
        self.assertEqual(out["udalosti"]["1801-cesky-snem"]["dolezitost"], 1)
        uh = [x["id"] for x in o["uhorsky"]["polozky"] if "id" in x]
        self.assertIn("1801-uhorsky-snem", uh)                  # Slovensko 1801 = Uhorsko
        self.assertNotIn("1801-cesky-snem", uh)
        sl = [x["id"] for x in o["slovak1930"]["polozky"] if "id" in x]
        self.assertNotIn("1930-uhorska-reforma", sl)              # po 1920 už nie
        self.assertIn("1950-fiktivna-dohoda", sl)

    def test_prikaz_web_a_kontrola(self):
        r = self.spusti("web")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(self.tmp, "web", "src", "generated", "udalosti.json"), encoding="utf-8") as fh:
            data = json.load(fh)
        self.assertEqual(sorted(data["osoby"]), ["ceska", "dcera", "slovak1930", "uhorsky"])
        r = self.spusti("kontrola")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("0 chýb", r.stdout)
        with open(os.path.join(self.tmp, "data", "historicke_udalosti.md"), encoding="utf-8") as fh:
            text = fh.read()
        text = text.replace("| 1950-fiktivna-dohoda |", "| 1801-cesky-snem |")
        with open(os.path.join(self.tmp, "data", "historicke_udalosti.md"), "w", encoding="utf-8") as fh:
            fh.write(text)
        r = self.spusti("kontrola")
        self.assertEqual(r.returncode, 1)
        self.assertIn("ID 1801-cesky-snem je už na riadku", r.stdout)
        r = self.spusti("web")                                   # duplicitné ID: na web ide len prvý výskyt
        self.assertIn("POZOR", r.stdout)

    def test_projekt_bez_suboru(self):
        os.remove(os.path.join(self.tmp, "data", "historicke_udalosti.md"))
        r = self.spusti("web")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(self.tmp, "web", "src", "generated", "udalosti.json"), encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["osoby"], {})
        self.assertIn("nie je", r.stdout)

    def test_osoba_vypis(self):
        r = self.spusti("osoba", "ceska")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Život: 1690 – 1805", r.stdout)
        self.assertIn("krajiny: CZ", r.stdout)
        self.assertIn("2 hlavné (vidno hneď)", r.stdout)            # 1 hlavná / 2–4 hlavné / 5+ hlavných
        self.assertIn("narodila sa dcéra – Mária Vymyslená, 3. 3. 1715", r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=1)
