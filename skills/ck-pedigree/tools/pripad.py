#!/usr/bin/env python3
"""Prípady sporných totožností (ck-pedigree): karta v data/kandidati.md + súbor data/pripady/<id>.json s výskytmi
osôb v zápisoch. Načo: pri nejasnej totožnosti (dvaja Janovia rovnakého mena, ktorá Anna …) mať na jednom mieste, ktoré zápisy,
osoby a roly kandidátov spájajú alebo odlišujú, čo je doklad a čo len stopa, a ktoré úseky kníh ešte nikto nečítal.

Nástroj nič nezlučuje ani nerozhoduje: priradenie výskytu kandidátovi zapisuje človek do súboru prípadu, nástroj ho
overí a zobrazí. Nemení osoby (st, istota, SIDE, RODINY, SAME) ani karty. Výskyty nejdú na web ani do GEDCOM-u.

Príkazy (z koreňa projektu):
  python3 -I tools/pripad.py prehlad <id>                     prehľad prípadu (Markdown), nič nemení
  python3 -I tools/pripad.py hladaj <id> <meno> [--rola R] [--obec O]
                                                             výskyty mena (aj s variantmi z prípadu) v zápisoch
                                                             s evidovanými účastníkmi; nič nemení
  python3 -I tools/pripad.py kontrola [<id>]                   schéma prípadov a účastníkov, odkazy, karty
  python3 -I tools/pripad.py ucastnici <kľúč> <vstup.json> [--prepis]
                                                             zapíše účastníkov (osoby a roly) k jednému zápisu

Účastník zápisu (data/zaznamy.json, nepovinné pole „ucastnici“ – jedna osoba v jednej roli):
  {"id": "u1", "rola": "kmotor", "meno": "Wenzel Nowak", "citanie": "iste" | "neiste",
   nepovinne "obec", "dom", "povolanie", "citacia" (krátka doslovná pasáž), "opis" (pri rola=ina povinný),
   "vztah": {"k": "<id iného účastníka>", "opis": "matka", "citacia": "mit seiner Mutter Ursula"}}
  meno v tvare zo zdroja, nečitateľné meno = „[nečitateľné]“; vztah = príbuzenstvo, ktoré rola nevystihuje, a KU KOMU
  sa viaže. Nepovinné pole zápisu „strana“ (strana / fólio) – samostatne od čísla snímky a odkazu.
  Roly: {ROLY}

Súbor prípadu data/pripady/<id>.json:
  {"id": "<id>", "karta": "K7", "osoba": 40,
   "varianty": [["Novák", "Nowak", "Nowack"], ["Jan", "Joannes", "Johann"]],          – rovnocenné tvary pre hladaj
   "kandidati": [{"id": "a", "nazov": "…", "varianty": ["…"], "osoba": 40,
                  "typ": "kandidat" | "suvisiaca", "vylucene": "dôvod je v karte, #31"}],
   "vyskyty":   [{"zapis": "<kľúč>" | "pracovny": "<id>", "ucastnik": "u1",
                  "stav": "nepriradeny" | "mozny" | "potvrdeny", "kandidati": ["a"],
                  "dovod": "…", "doklad": "#12"}],                                      – potvrdený: 1 kandidát + dôvod + doklad
   "pracovne":  [{"id": "w1", "druh": "N", "datum": "20. 4. 1716", "svazek": "…", "snimek": 131,
                  "strana": "s. 257" | "poradie": 2, "odkaz": "…", "obec": "…", "zdroj": "…",
                  "ucastnici": […], "zapis": "<kľúč, keď je výskyt zapísaný ako trvalý zápis>"}],
   "pokrytie":  [{"svazek": "…", "snimky": "6-191", "stlpce": ["kmotri"], "popis": "…", "dennik": [1666]}]}
  Karta v data/kandidati.md má riadok „- **Prípad:** <id>“; otázku a stav nástroj berie z karty.
"""
import argparse
import json
import os
import re
import sys
import unicodedata

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
DATA = os.path.join(ROOT, "data")
sys.path.insert(0, TOOLS)
import rozsah  # noqa: E402  (evidencia prečítaných rozsahov – pokrytie počíta ona)
import zapis   # noqa: E402  (zápis do JSON bez zmeny formátu)

ROLY = ("dieta", "otec", "matka", "zenich", "nevesta", "otec_zenicha", "matka_zenicha", "otec_nevesty",
        "matka_nevesty", "kmotor", "kmotra", "svedok", "zomrely", "manzel", "manzelka", "ina")
__doc__ = __doc__.replace("{ROLY}", " ".join(ROLY))
CITANIE = ("iste", "neiste")
STAVY = ("nepriradeny", "mozny", "potvrdeny")
TYPY_KANDIDATA = ("kandidat", "suvisiaca")
POLIA_UCASTNIKA = {"id", "rola", "meno", "citanie", "obec", "dom", "povolanie", "citacia", "opis", "vztah"}
POLIA_VZTAHU = {"k", "opis", "citacia"}
# rola osoby → roly jej rodičov v tom istom zápise
RODICIA = {"dieta": ("otec", "matka"), "zomrely": ("otec", "matka"),
           "zenich": ("otec_zenicha", "matka_zenicha"), "nevesta": ("otec_nevesty", "matka_nevesty")}
# rola osoby → roly jej manžela / manželky v tom istom zápise
PARTNER = {"zenich": ("nevesta",), "nevesta": ("zenich",), "otec": ("matka",), "matka": ("otec",),
           "otec_zenicha": ("matka_zenicha",), "matka_zenicha": ("otec_zenicha",),
           "otec_nevesty": ("matka_nevesty",), "matka_nevesty": ("otec_nevesty",), "zomrely": ("manzel", "manzelka")}
DRUH = {"N": "krst", "O": "sobáš", "Z": "úmrtie", "S": "sčítanie", "P": "pozemková kniha"}
PRIPONY = ("", "in", "inn", "a", "ova")   # ženské tvary priezviska (Nowakin, Nováková)


class Chyba(Exception):
    pass


def fold(t):
    return "".join(c for c in unicodedata.normalize("NFD", str(t).lower()) if unicodedata.category(c) != "Mn")


def slova(t):
    return re.findall(r"[a-z0-9]+", fold(t))


def rel(p):
    return os.path.relpath(p, ROOT)


def jload(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except ValueError as e:
        raise Chyba(f"{rel(path)} sa nedá prečítať: {e}")


def bunka(t):
    return str(t if t is not None else "").replace("|", "/").replace("\n", " ").strip()


def pocet(n, jeden, dva, vela):
    """Slovenský tvar podľa počtu: 1 / 2–4 / 0 a 5+ (1 prípad, 2 prípady, 5 prípadov)."""
    return f"{n} " + (jeden if n == 1 else dva if 2 <= n <= 4 else vela)


def rok(datum):
    m = re.search(r"1[0-9]{3}", str(datum or ""))
    return int(m.group()) if m else 9999


# ---------------------------------------------------------------- načítanie

def nacitaj_zaznamy():
    zaz = jload(os.path.join(DATA, "zaznamy.json"), [])
    if not isinstance(zaz, list):
        raise Chyba("data/zaznamy.json musí byť zoznam [ … ]")
    return {z.get("klic"): z for z in zaz if isinstance(z, dict)}


def nacitaj_karty():
    path = os.path.join(DATA, "kandidati.md")
    text = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
    karty = {}
    for blok in re.split(r"\n(?=## )", text):
        m = re.match(r"## (K\d+)\b\s*[–-]?\s*(.*)", blok)
        if not m:
            continue
        stav = re.search(r"\*\*Stav:\*\*\s*(.+)", blok)
        pr = re.search(r"\*\*Pr[íi]pad:\*\*\s*`?([\w.-]+)`?", blok)
        karty.setdefault(m.group(1), []).append({
            "id": m.group(1), "nadpis": m.group(2).strip(), "stav": stav.group(1).strip() if stav else "",
            "pripad": pr.group(1) if pr else None})
    return karty


def cesta_pripadu(pid):
    return os.path.join(DATA, "pripady", pid + ".json")


def nacitaj_pripad(pid):
    path = cesta_pripadu(pid)
    if not os.path.exists(path):
        raise Chyba(f"prípad „{pid}“: súbor {rel(path)} neexistuje")
    pr = jload(path, None)
    if not isinstance(pr, dict):
        raise Chyba(f"{rel(path)}: očakávam objekt {{ … }}")
    return pr


def mena_osob():
    try:
        ns = {}
        exec(open(os.path.join(DATA, "osoby.py"), encoding="utf-8-sig").read(), ns)
        return {k: p.get("n") for k, p in ns.get("P", {}).items()}
    except Exception:   # meno osoby je len doplnok výpisu
        return {}


class Kontext:
    """Všetko, čo prípad potrebuje: zápisy, zväzky, karta, zdroje výskytov (zápisy aj pracovné citácie)."""

    def __init__(self, pid):
        self.pid = pid
        self.pr = nacitaj_pripad(pid)
        self.zaz = nacitaj_zaznamy()
        self.svazky = jload(os.path.join(DATA, "svazky.json"), {})
        karty = nacitaj_karty().get(self.pr.get("karta"), [])
        self.karta = karty[0] if karty else None
        self.kandidati = {k.get("id"): k for k in self.pr.get("kandidati", []) if isinstance(k, dict)}
        self.alias = {}    # pracovné id → trvalý kľúč (pracovná citácia už zapísaná ako zápis)
        self.zdroje = {}
        for w in self.pr.get("pracovne", []):
            if isinstance(w, dict) and w.get("zapis"):
                self.alias[w.get("id")] = w["zapis"]
        prac = {w.get("id"): w for w in self.pr.get("pracovne", []) if isinstance(w, dict)}
        for wid, w in prac.items():
            if wid not in self.alias:
                self.zdroje[wid] = self.zdroj(w, pracovna=True)
        kluce = [v.get("zapis") for v in self.pr.get("vyskyty", []) if isinstance(v, dict) and v.get("zapis")]
        kluce += list(self.alias.values())
        for k in kluce:
            if k in self.zaz and k not in self.zdroje:
                povodna = next((prac[w] for w, kk in self.alias.items() if kk == k), None)
                self.zdroje[k] = self.zdroj(self.zaz[k], pracovna=False, povodna=povodna)

    def zdroj(self, z, pracovna, povodna=None):
        sv = self.svazky.get(z.get("svazek", ""), {}) if isinstance(self.svazky, dict) else {}
        ucast = z.get("ucastnici") or (povodna or {}).get("ucastnici") or []
        return {"ref": z.get("id") if pracovna else z.get("klic"), "pracovna": pracovna,
                "datum": z.get("datum", ""), "druh": z.get("druh", ""), "nazov": z.get("nazev", ""),
                "svazek": z.get("svazek", ""), "svazek_nazov": sv.get("svazek", ""),
                "snimek": z.get("snimek"), "strana": z.get("strana") or (povodna or {}).get("strana"),
                "poradie": z.get("poradie"), "odkaz": z.get("odkaz") or sv.get("url", ""),
                "obec": z.get("obec", "") or (povodna or {}).get("obec", ""),
                "ucastnici": [u for u in ucast if isinstance(u, dict)],
                "zdroj_text": z.get("zdroj", "") or (povodna or {}).get("zdroj", "")}

    def ref(self, v):
        r = v.get("zapis") or v.get("pracovny")
        return self.alias.get(r, r)

    def vyskyty(self):
        """[(výskyt, zdroj, účastník)] bez duplicít (rovnaký zdroj a účastník len raz), v poradí podľa roku."""
        videne, out = set(), []
        for v in self.pr.get("vyskyty", []):
            if not isinstance(v, dict):
                continue
            r = self.ref(v)
            z = self.zdroje.get(r)
            u = next((x for x in (z or {}).get("ucastnici", []) if x.get("id") == v.get("ucastnik")), None)
            if z is None or u is None or (r, u.get("id")) in videne:
                continue
            videne.add((r, u.get("id")))
            out.append((v, z, u))
        return sorted(out, key=lambda t: (rok(t[1]["datum"]), str(t[1]["ref"]), str(t[2].get("id"))))


def popis_zdroja(z):
    sv = z["svazek_nazov"] or z["svazek"]
    t = f"{sv}, sn. {z['snimek']}" if z.get("snimek") not in (None, "") else sv
    if z.get("strana"):
        t += f", {z['strana']}"
    if z.get("poradie"):
        t += f", {z['poradie']}. zápis"
    if z.get("odkaz"):
        t += f" – {z['odkaz']}"
    return t


def obec_ucastnika(z, u):
    return " ".join(x for x in (u.get("obec") or z.get("obec") or "", f"č. {u['dom']}" if u.get("dom") else "") if x)


def meno_ucastnika(u):
    t = u.get("meno", "")
    if u.get("povolanie"):
        t += f", {u['povolanie']}"
    if u.get("rola") == "ina" and u.get("opis"):
        t += f" ({u['opis']})"
    return t


def ref_text(z):
    return f"`{z['ref']}`" + (" (pracovný výskyt)" if z["pracovna"] else "")


# ---------------------------------------------------------------- kontrola

def over_ucastnikov(ucastnici, kde):
    chyby = []
    if not isinstance(ucastnici, list):
        return [f"{kde}: „ucastnici“ musí byť zoznam [ … ]"]
    ids = []
    for i, u in enumerate(ucastnici, 1):
        miesto = f"{kde}, účastník č. {i}"
        if not isinstance(u, dict):
            chyby.append(f"{miesto}: musí byť objekt {{ … }}")
            continue
        uid = u.get("id")
        if not isinstance(uid, str) or not uid.strip():
            chyby.append(f"{miesto}: chýba „id“")
        else:
            miesto = f"{kde}, účastník „{uid}“"
            if uid in ids:
                chyby.append(f"{miesto}: id sa v zápise opakuje")
            ids.append(uid)
        if u.get("rola") not in ROLY:
            chyby.append(f"{miesto}: neplatná rola „{u.get('rola')}“ (povolené: {', '.join(ROLY)})")
        elif u.get("rola") == "ina" and not str(u.get("opis") or "").strip():
            chyby.append(f"{miesto}: pri role „ina“ chýba „opis“ (napr. kupujúci, dedič)")
        if not isinstance(u.get("meno"), str) or not u.get("meno", "").strip():
            chyby.append(f"{miesto}: chýba „meno“ (nečitateľné meno zapíš ako „[nečitateľné]“, nedopĺňaj ho)")
        if u.get("citanie") not in CITANIE:
            chyby.append(f"{miesto}: „citanie“ musí byť „iste“ alebo „neiste“")
        nezname = sorted(set(u) - POLIA_UCASTNIKA)
        if nezname:
            chyby.append(f"{miesto}: neznáme pole {', '.join(nezname)}")
        for p in ("obec", "dom", "povolanie", "citacia", "opis"):
            if p in u and not isinstance(u[p], (str, int)):
                chyby.append(f"{miesto}: pole „{p}“ musí byť text")
    for u in ucastnici:
        if not isinstance(u, dict) or u.get("vztah") is None:
            continue
        v, miesto = u["vztah"], f"{kde}, účastník „{u.get('id')}“"
        if not isinstance(v, dict) or not v.get("k") or not str(v.get("opis") or "").strip():
            chyby.append(f"{miesto}: „vztah“ potrebuje „k“ (ku komu) a „opis“ (napr. matka)")
        elif v["k"] == u.get("id"):
            chyby.append(f"{miesto}: vzťah nemôže ukazovať sám na seba")
        elif v["k"] not in ids:
            chyby.append(f"{miesto}: vzťah ukazuje na neexistujúceho účastníka „{v['k']}“")
        elif set(v) - POLIA_VZTAHU:
            chyby.append(f"{miesto}: vo „vztah“ neznáme pole {', '.join(sorted(set(v) - POLIA_VZTAHU))}")
    return chyby


def over_pripad(pr, path, zaz, karty, svazky):
    chyby, upoz = [], []
    kde = rel(path)
    pid = os.path.splitext(os.path.basename(path))[0]
    if pr.get("id") != pid:
        chyby.append(f"{kde}: „id“ je „{pr.get('id')}“, súbor sa volá „{pid}“ – musia sa zhodovať")
    kid = pr.get("karta")
    if not kid:
        chyby.append(f"{kde}: chýba „karta“ (K… z data/kandidati.md)")
    elif kid not in karty:
        chyby.append(f"{kde}: karta {kid} v data/kandidati.md nie je")
    else:
        if len(karty[kid]) > 1:
            chyby.append(f"data/kandidati.md: karta {kid} je tam {len(karty[kid])}× – čísla kariet musia byť jedinečné")
        kp = karty[kid][0]["pripad"]
        if kp is None:
            upoz.append(f"karta {kid} nemá riadok „- **Prípad:** {pid}“ – z karty sa do prípadu nedá prejsť")
        elif kp != pid:
            chyby.append(f"karta {kid} odkazuje na prípad „{kp}“, nie na „{pid}“ – dve otázky sa nesmú miešať")
    kand = pr.get("kandidati", [])
    if not isinstance(kand, list):
        chyby.append(f"{kde}: „kandidati“ musí byť zoznam")
        kand = []
    kids = []
    for k in kand:
        if not isinstance(k, dict) or not k.get("id") or not k.get("nazov"):
            chyby.append(f"{kde}: kandidát potrebuje „id“ a „nazov“ ({k})")
            continue
        if k["id"] in kids:
            chyby.append(f"{kde}: kandidát „{k['id']}“ je tam dvakrát")
        kids.append(k["id"])
        if k.get("typ", "kandidat") not in TYPY_KANDIDATA:
            chyby.append(f"{kde}: kandidát „{k['id']}“: typ musí byť {' alebo '.join(TYPY_KANDIDATA)}")
        if not isinstance(k.get("varianty", []), list):
            chyby.append(f"{kde}: kandidát „{k['id']}“: varianty musia byť zoznam")
    var = pr.get("varianty", [])
    if not (isinstance(var, list) and all(isinstance(g, list) and all(isinstance(x, str) for x in g) for g in var)):
        chyby.append(f"{kde}: „varianty“ musia byť zoznam skupín, napr. [[\"Novák\", \"Nowak\"]]")
    prac, ucast = {}, {}
    for w in pr.get("pracovne", []):
        if not isinstance(w, dict) or not w.get("id"):
            chyby.append(f"{kde}: pracovný výskyt bez „id“")
            continue
        wid, miesto = w["id"], f"{kde}, pracovný výskyt „{w['id']}“"
        if wid in prac or wid in zaz:
            chyby.append(f"{miesto}: id sa opakuje (alebo je rovnaké ako kľúč zápisu)")
        prac[wid] = w
        for p in ("druh", "datum", "svazek"):
            if not w.get(p):
                chyby.append(f"{miesto}: chýba „{p}“")
        if not isinstance(w.get("snimek"), int):
            chyby.append(f"{miesto}: „snimek“ musí byť číslo (číslo snímky v prehliadači)")
        if not w.get("strana") and not w.get("poradie"):
            chyby.append(f"{miesto}: chýba „strana“ alebo „poradie“ – dva zápisy na jednej snímke sa inak nerozlíšia")
        chyby += over_ucastnikov(w.get("ucastnici", []), miesto)
        if w.get("svazek") and isinstance(svazky, dict) and w["svazek"] not in svazky:
            upoz.append(f"{miesto}: zväzok „{w['svazek']}“ nie je v data/svazky.json")
        if w.get("zapis"):
            if w["zapis"] not in zaz:
                chyby.append(f"{miesto}: „zapis“ ukazuje na neexistujúci zápis „{w['zapis']}“")
            else:
                zu = zaz[w["zapis"]].get("ucastnici")
                if zu and w.get("ucastnici") and [(u.get("id"), u.get("rola"), u.get("meno")) for u in zu] != \
                        [(u.get("id"), u.get("rola"), u.get("meno")) for u in w["ucastnici"]]:
                    upoz.append(f"{miesto}: účastníci sa líšia od zápisu „{w['zapis']}“ – platia účastníci zápisu")
                ucast[wid] = zu or w.get("ucastnici", [])
                continue
        ucast[wid] = w.get("ucastnici", [])
    alias = {wid: w["zapis"] for wid, w in prac.items() if w.get("zapis")}
    videne, priradenie, stavy = {}, {}, {}
    for i, v in enumerate(pr.get("vyskyty", []), 1):
        miesto = f"{kde}, výskyt č. {i}"
        if not isinstance(v, dict):
            chyby.append(f"{miesto}: musí byť objekt")
            continue
        if bool(v.get("zapis")) == bool(v.get("pracovny")):
            chyby.append(f"{miesto}: uveď práve jedno z „zapis“ alebo „pracovny“")
            continue
        if v.get("zapis"):
            r = v["zapis"]
            if r not in zaz:
                chyby.append(f"{miesto}: zápis „{r}“ v data/zaznamy.json nie je")
                continue
            uc = zaz[r].get("ucastnici") or []
            if not uc:
                upoz.append(f"{miesto}: zápis „{r}“ ešte nemá účastníkov (pripad.py ucastnici …)")
        else:
            if v["pracovny"] not in prac:
                chyby.append(f"{miesto}: pracovný výskyt „{v['pracovny']}“ v prípade nie je")
                continue
            r = alias.get(v["pracovny"], v["pracovny"])
            uc = ucast.get(v["pracovny"], [])
        miesto = f"{miesto} ({r}, {v.get('ucastnik')})"
        if v.get("ucastnik") not in [u.get("id") for u in uc if isinstance(u, dict)]:
            chyby.append(f"{miesto}: účastník „{v.get('ucastnik')}“ v zápise nie je")
        st, kk = v.get("stav"), v.get("kandidati", [])
        if st not in STAVY:
            chyby.append(f"{miesto}: stav musí byť {', '.join(STAVY)}")
        if not isinstance(kk, list):
            chyby.append(f"{miesto}: „kandidati“ musí byť zoznam")
            kk = []
        for k in kk:
            if k not in kids:
                chyby.append(f"{miesto}: kandidát „{k}“ v prípade nie je")
        if st == "nepriradeny" and kk:
            chyby.append(f"{miesto}: nepriradený výskyt nemá mať kandidátov")
        if st == "mozny" and not kk:
            chyby.append(f"{miesto}: možný výskyt potrebuje aspoň jedného kandidáta")
        if st == "potvrdeny":
            if len(kk) != 1:
                chyby.append(f"{miesto}: potvrdený výskyt má mať práve jedného kandidáta (má {len(kk)})")
            if not str(v.get("dovod") or "").strip() or not str(v.get("doklad") or "").strip():
                chyby.append(f"{miesto}: pri potvrdení chýba „dovod“ alebo „doklad“ (zápis / číslo denníka)")
        kluc = (r, v.get("ucastnik"))
        if kluc in videne:
            upoz.append(f"{miesto}: ten istý výskyt je evidovaný dvakrát (č. {videne[kluc]} a č. {i}) – zobrazí sa raz")
            if (stavy[kluc] != (st, tuple(map(str, kk)))
                    and not (st == "potvrdeny" and priradenie.get(kluc))):   # dve potvrdenia rieši konflikt nižšie
                chyby.append(f"{miesto}: ten istý výskyt má v č. {videne[kluc]} iný stav alebo kandidátov "
                             f"({stavy[kluc][0]} / {st}) – prehľad ukáže len prvý; nechaj jeden")
            if st == "potvrdeny" and priradenie.get(kluc) and priradenie[kluc] != tuple(kk):
                chyby.append(f"{miesto}: konflikt totožnosti – výskyt je potvrdený pre {priradenie[kluc]} aj {tuple(kk)}")
        videne.setdefault(kluc, i)
        stavy.setdefault(kluc, (st, tuple(map(str, kk))))
        if st == "potvrdeny":
            priradenie.setdefault(kluc, tuple(kk))
    for c in pr.get("pokrytie", []):
        if not isinstance(c, dict) or not c.get("svazek"):
            chyby.append(f"{kde}: cieľ pokrytia potrebuje „svazek“")
            continue
        if isinstance(svazky, dict) and c["svazek"] not in svazky:
            upoz.append(f"{kde}: pokrytie – zväzok „{c['svazek']}“ nie je v data/svazky.json")
        if c.get("snimky"):
            _, zle = rozsah.snimky_rozbor(c["snimky"])
            if zle:
                chyby.append(f"{kde}: pokrytie {c['svazek']} – snímky „{'; '.join(zle)}“ sa nedajú prečítať (napr. 6-191)")
        if not isinstance(c.get("stlpce", []), list) or not isinstance(c.get("dennik", []), list):
            chyby.append(f"{kde}: pokrytie {c['svazek']} – „stlpce“ a „dennik“ musia byť zoznamy")
    return chyby, upoz


def kontrola(pid=None):
    zaz = nacitaj_zaznamy()
    karty = nacitaj_karty()
    svazky = jload(os.path.join(DATA, "svazky.json"), {})
    chyby, upoz = [], []
    s_ucast = [k for k, z in zaz.items() if "ucastnici" in z or "strana" in z]
    for k in s_ucast:
        if "ucastnici" in zaz[k]:
            chyby += over_ucastnikov(zaz[k]["ucastnici"], f"zápis {k}")
        if "strana" in zaz[k] and not isinstance(zaz[k]["strana"], str):
            chyby.append(f"zápis {k}: „strana“ musí byť text (napr. „s. 52“, „fol. 85“)")
    adr = os.path.join(DATA, "pripady")
    subory = sorted(f for f in os.listdir(adr) if f.endswith(".json")) if os.path.isdir(adr) else []
    if pid:
        subory = [pid + ".json"]
        if not os.path.exists(cesta_pripadu(pid)):
            raise Chyba(f"prípad „{pid}“: súbor {rel(cesta_pripadu(pid))} neexistuje")
    for f in subory:
        path = os.path.join(adr, f)
        try:
            pr = jload(path, None)
        except Chyba as e:
            chyby.append(str(e))
            continue
        if not isinstance(pr, dict):
            chyby.append(f"{rel(path)}: očakávam objekt {{ … }}")
            continue
        c, u = over_pripad(pr, path, zaz, karty, svazky)
        chyby += c
        upoz += u
    odkazy = {}
    if not pid:
        for kid, kk in karty.items():
            for k in kk:
                if k["pripad"]:
                    odkazy.setdefault(k["pripad"], []).append(kid)
                    if not os.path.exists(cesta_pripadu(k["pripad"])):
                        chyby.append(f"karta {kid} odkazuje na prípad „{k['pripad']}“, ale "
                                     f"{rel(cesta_pripadu(k['pripad']))} neexistuje")
        for p, kk in odkazy.items():
            if len(kk) > 1:
                chyby.append(f"prípad „{p}“ má viac kariet ({', '.join(kk)}) – jedna karta = jedna otázka")
    if not subory and not s_ucast and not pid and not odkazy:
        print("pripad kontrola: žiadne prípady ani účastníci zápisov – nie je čo kontrolovať")
        return 0
    for c in chyby:
        print("CHYBA:", c)
    for u in upoz:
        print("upozornenie:", u)
    print(f"pripad kontrola: {pocet(len(subory), 'prípad', 'prípady', 'prípadov')}, "
          f"{pocet(len(s_ucast), 'zápis', 'zápisy', 'zápisov')} s účastníkmi – "
          f"{pocet(len(chyby), 'chyba', 'chyby', 'chýb')}, {pocet(len(upoz), 'upozornenie', 'upozornenia', 'upozornení')}")
    return 1 if chyby else 0


def kontext_s_kontrolou(pid):
    """Kontext prípadu; pri chybách v prípade zastaví s ich zoznamom (výpis z pokazených dát by klamal)."""
    path = cesta_pripadu(pid)
    pr = nacitaj_pripad(pid)
    c, _ = over_pripad(pr, path, nacitaj_zaznamy(), nacitaj_karty(), jload(os.path.join(DATA, "svazky.json"), {}))
    if c:
        raise Chyba(f"prípad „{pid}“ má chyby – najprv ich oprav (pripad.py kontrola {pid}):\n  " + "\n  ".join(c))
    return Kontext(pid)


# ---------------------------------------------------------------- pokrytie

def pokrytie_ciela(c):
    """Riadky Markdownu o pokrytí jedného cieľa (len z data/rozsahy.jsonl cez rozsah.py)."""
    sv = c["svazek"]
    out = [f"### {sv}" + (f" – {c['popis']}" if c.get("popis") else "")]
    snimky = rozsah.snimky_rozbor(c.get("snimky"))[0] if c.get("snimky") else set()
    dennik = set(c["dennik"]) if c.get("dennik") else None
    if not snimky:
        out.append("- **pokrytie neurčené** – cieľový rozsah snímok nie je známy")
        for text, d, typ in rozsah.neurcene(sv):
            out.append(f"- neurčené: „{text}“ ({typ}, #{d})")
        return out
    out.append(f"- cieľ: sn. {rozsah.zhrn(sorted(snimky))}"
               + (f" · stĺpce: {', '.join(c['stlpce'])}" if c.get("stlpce") else "")
               + (f" · len čítania #{', #'.join(map(str, sorted(dennik)))}" if dennik else ""))
    for stl in (c.get("stlpce") or [None]):
        p = rozsah.pokrytie(sv, snimky, stl, dennik)
        naz = (("ano", "prečítané"), ("cast", "len časť"), ("pomocnik", "len pomocník (neoverené)")) if stl else \
            (("cele", "prečítané celé"), ("cele-cast", "celé, len časť snímky"), ("stlpce", "len vybrané stĺpce"),
             ("mena", "len stĺpec mien"), ("neuplne", "nečitateľné / neúplné"), ("nahlad", "len náhľad"),
             ("index", "len index / register"))
        pred = f"stĺpec „{stl}“: " if stl else ""
        for typ, text in naz:
            cisla = sorted(s for s, t in p["typ"].items() if t == typ)
            if cisla:
                dd = sorted({d for s in cisla for d in p["dennik"].get(s, ()) if d is not None})
                out.append(f"- {pred}{text}: {rozsah.zhrn(cisla)}" + (f" (#{', #'.join(map(str, dd))})" if dd else ""))
        hotove = {s for s, t in p["typ"].items() if t == ("ano" if stl else "cele")}
        chyba = sorted(snimky - set(p["typ"]))
        out.append(f"- {pred}**neprečítané: {rozsah.zhrn(chyba) or '–'}**"
                   + ("" if snimky <= hotove else " · pozor: nie všetko je prečítané celé"))
    for text, d, typ in p["neurcene"]:
        out.append(f"- neurčené: „{text}“ ({typ}, #{d}) – snímky sa nedajú strojovo prečítať, nepočítajú sa")
    return out


# ---------------------------------------------------------------- prehľad

def tabulka(riadky, posledny="Priradenie"):
    out = [f"| Zápis | Dátum | Obec | Rola | Meno (zo zdroja) | Čítanie | Zdroj | {posledny} |",
           "|---|---|---|---|---|---|---|---|"]
    for z, u, extra in riadky:
        out.append("| " + " | ".join(bunka(x) for x in (
            ref_text(z), z["datum"], obec_ucastnika(z, u), u.get("rola"), meno_ucastnika(u), u.get("citanie"),
            popis_zdroja(z), extra)) + " |")
    return out


def vztahy_k(z, u):
    """Účastníci zápisu, ktorých vzťah sa viaže k účastníkovi u: [(iný, opis, citácia)]."""
    return [(p, p["vztah"].get("opis", ""), p["vztah"].get("citacia", "")) for p in z["ucastnici"]
            if isinstance(p.get("vztah"), dict) and p["vztah"].get("k") == u.get("id")]


def rodina_kandidata(vys):
    """Rodičia a manželia z potvrdených výskytov kandidáta – len z rolí a výslovných vzťahov v tom istom zápise."""
    otec, matka, partner, bez_otca, bez_matky = [], [], [], [], []
    for _, z, u in vys:
        r = u.get("rola")
        rel_k = vztahy_k(z, u)
        if r in RODICIA:
            ro, rm = RODICIA[r]
            o = [p for p in z["ucastnici"] if p.get("rola") == ro]
            m = [p for p in z["ucastnici"] if p.get("rola") == rm]
            o += [p for p, op, _ in rel_k if fold(op).startswith("otec")]
            m += [p for p, op, _ in rel_k if fold(op).startswith("matk")]
            otec += [(p, z, u) for p in o]
            matka += [(p, z, u) for p in m]
            if not o:
                bez_otca.append((z, u))
            if not m:
                bez_matky.append((z, u))
        else:
            otec += [(p, z, u) for p, op, _ in rel_k if fold(op).startswith("otec")]
            matka += [(p, z, u) for p, op, _ in rel_k if fold(op).startswith("matk")]
        partner += [(p, z, u) for p in z["ucastnici"] if p.get("rola") in PARTNER.get(r, ())]
        partner += [(p, z, u) for p, op, _ in rel_k if fold(op).startswith("manzel")]
    return otec, matka, partner, bez_otca, bez_matky


def riadok_rodiny(p, z, u):
    cit = p.get("citacia") or (p.get("vztah") or {}).get("citacia") or u.get("citacia")
    return (f"„{p.get('meno')}“ – {ref_text(z)} {z['datum']} (kandidát je tu {u.get('rola')}, táto osoba "
            f"{p.get('rola')}{', vzťah: ' + p['vztah']['opis'] if isinstance(p.get('vztah'), dict) else ''}, "
            f"čítanie {p.get('citanie')})" + (f" – „{cit}“" if cit else ""))


def prehlad(pid):
    K = kontext_s_kontrolou(pid)
    pr, mena = K.pr, mena_osob()
    out = [f"# Prípad `{pid}`" + (f" · karta {K.karta['id']}" if K.karta else "")]
    if K.karta:
        out += [f"**Otázka (karta {K.karta['id']}):** {K.karta['nadpis']}", "",
                f"**Stav karty:** {K.karta['stav'] or '— (karta nemá riadok Stav)'}"]
    else:
        out.append(f"**Karta {pr.get('karta')} v data/kandidati.md nie je** – otázku a stav nemám odkiaľ vziať.")
    if pr.get("osoba") is not None:
        out += ["", f"**Osoba:** {pr['osoba']}" + (f" {mena[pr['osoba']]}" if mena.get(pr["osoba"]) else "")]
    out += ["", "Priradenia výskytov sú zo súboru prípadu (rozhodol človek); nástroj nič nezlučuje ani nemení.", ""]
    vys = K.vyskyty()
    for typ, nadpis in (("kandidat", "Kandidáti"), ("suvisiaca", "Súvisiace osoby (nie kandidáti otázky)")):
        kk = [k for k in pr.get("kandidati", []) if k.get("typ", "kandidat") == typ]
        if not kk:
            continue
        out.append(f"## {nadpis}")
        for k in kk:
            hl = f"### `{k['id']}` – {k['nazov']}"
            if k.get("osoba") is not None:
                hl += f" · osoba {k['osoba']}" + (f" ({mena[k['osoba']]})" if mena.get(k["osoba"]) else "")
            out.append(hl)
            if k.get("vylucene"):
                out.append(f"**VYLÚČENÝ** – dôvod v karte {pr.get('karta')} ({k['vylucene']})")
            if k.get("varianty"):
                out.append("Varianty: " + ", ".join(k["varianty"]))
            pot = [t for t in vys if t[0].get("stav") == "potvrdeny" and k["id"] in t[0].get("kandidati", [])]
            moz = [t for t in vys if t[0].get("stav") == "mozny" and k["id"] in t[0].get("kandidati", [])]
            if pot:
                out += ["", "**Potvrdené výskyty**"] + tabulka(
                    [(z, u, f"{v.get('dovod')} [{v.get('doklad')}]") for v, z, u in pot], "Dôvod [doklad]")
            if moz:
                out += ["", "**Možné výskyty** (neisté – nie sú doklad)"] + tabulka(
                    [(z, u, "aj: " + ", ".join(x for x in v["kandidati"] if x != k["id"]) if len(v["kandidati"]) > 1
                      else (v.get("dovod") or "")) for v, z, u in moz])
            if not pot and not moz:
                out.append("_Bez evidovaných výskytov._")
            if typ == "kandidat" and pot:
                otec, matka, partner, bez_o, bez_m = rodina_kandidata(pot)
                out += ["", "**Rodičia a manželia podľa potvrdených výskytov** (len roly a výslovné vzťahy v tom istom zápise)"]
                out += [f"- otec: {riadok_rodiny(*t)}" for t in otec] or ["- otec: — žiadny potvrdený výskyt ho neuvádza"]
                out += [f"- matka: {riadok_rodiny(*t)}" for t in matka] or ["- matka: — žiadny potvrdený výskyt ju neuvádza"]
                out += [f"- otca neuvádza: {ref_text(z)} {z['datum']} (rola {u.get('rola')})" for z, u in bez_o]
                out += [f"- matku neuvádza: {ref_text(z)} {z['datum']} (rola {u.get('rola')})" for z, u in bez_m]
                out += [f"- manžel/manželka podľa zápisu: {riadok_rodiny(*t)}" for t in partner]
            vz = []
            for v, z, u in pot + moz:
                vz += [f"- „{p.get('meno')}“ – {op} (k „{u.get('meno')}“): „{cit}“ – {ref_text(z)}" if cit else
                       f"- „{p.get('meno')}“ – {op} (k „{u.get('meno')}“) – {ref_text(z)}" for p, op, cit in vztahy_k(z, u)]
                if isinstance(u.get("vztah"), dict):
                    ciel = next((p for p in z["ucastnici"] if p.get("id") == u["vztah"]["k"]), {})
                    vz.append(f"- sám/sama je {u['vztah']['opis']} osoby „{ciel.get('meno')}“ (rola {ciel.get('rola')}) – "
                              f"{ref_text(z)}" + (f": „{u['vztah']['citacia']}“" if u["vztah"].get("citacia") else ""))
            if vz:
                out += ["", "**Vzťahy zo zápisov** (viažu sa len k uvedenej osobe)"] + vz
            out.append("")
    nep = [t for t in vys if t[0].get("stav") == "nepriradeny"]
    out.append("## Nepriradené výskyty")
    out += tabulka([(z, u, v.get("dovod") or "") for v, z, u in nep], "Poznámka") if nep else ["_Žiadne._"]
    out += ["", "## Opakujúce sa mená, domácnosti a roly (pozorovanie – nič nezlučuje)"]
    out += opakovania(K, vys)
    out += ["", "## Pokrytie (z data/rozsahy.jsonl)"]
    if pr.get("pokrytie"):
        for c in pr["pokrytie"]:
            out += pokrytie_ciela(c)
    else:
        out.append("_Prípad nemá cieľové zväzky – pokrytie neurčené._")
    print("\n".join(out))
    return 0


def opakovania(K, vys):
    out, mena, dom = [], {}, {}
    for z in sorted(K.zdroje.values(), key=lambda z: (rok(z["datum"]), str(z["ref"]))):
        for u in z["ucastnici"]:
            kl = " ".join(slova(re.sub(r"\(\?\)|\[.*?\]", "", u.get("meno", ""))))
            if kl:
                mena.setdefault(kl, []).append(f"{ref_text(z)} ({u.get('rola')})")
        for ro, rm in set(RODICIA.values()):
            o = [u.get("meno") for u in z["ucastnici"] if u.get("rola") == ro]
            m = [u.get("meno") for u in z["ucastnici"] if u.get("rola") == rm]
            if o or m:
                kl = f"{' / '.join(o) or '?'} × {' / '.join(m) or '?'}"
                dom.setdefault(fold(kl), [kl, []])[1].append(ref_text(z))
    rep = [(k, v) for k, v in mena.items() if len({x.split(" (")[0] for x in v}) > 1]   # aspoň dva rôzne zápisy
    out.append("**Rovnaké meno vo viacerých zápisoch:**")
    out += [f"- {k}: {'; '.join(v)}" for k, v in sorted(rep)] or ["- —"]
    out.append("**Domácnosti (otec × matka) v zápisoch prípadu:**")
    out += [f"- {v[0]}: {'; '.join(v[1])}" for _, v in sorted(dom.items())] or ["- —"]
    out.append("**Roly priradených výskytov:**")
    roly = {}
    for v, z, u in vys:
        for k in v.get("kandidati", []):
            roly.setdefault(k, {}).setdefault(f"{u.get('rola')} ({v.get('stav')})", 0)
            roly[k][f"{u.get('rola')} ({v.get('stav')})"] += 1
    out += [f"- `{k}`: " + ", ".join(f"{r} {n}×" for r, n in sorted(rr.items())) for k, rr in roly.items()] or ["- —"]
    return out


# ---------------------------------------------------------------- hľadanie

def hladaj(pid, meno, rola=None, obec=None):
    K = kontext_s_kontrolou(pid)
    skupiny = [{fold(x) for x in g} for g in K.pr.get("varianty", [])]
    dotaz = []
    for s in slova(meno):
        alt = {s}
        for g in skupiny:
            if s in g:
                alt |= g
        dotaz.append({a for x in alt for a in slova(x)} | alt)

    def sedi(u):
        mm = slova(u.get("meno", ""))
        return all(any(m == a + p for m in mm for a in alt for p in PRIPONY) for alt in dotaz)

    priradenia = {}
    for v in K.pr.get("vyskyty", []):
        if isinstance(v, dict):
            priradenia.setdefault((K.ref(v), v.get("ucastnik")), v)
    zdroje = dict(K.zdroje)
    sv_ciele = {c.get("svazek") for c in K.pr.get("pokrytie", []) if isinstance(c, dict)}
    sv_ciele |= {z["svazek"] for z in K.zdroje.values()}
    for k, z in K.zaz.items():   # zápisy s účastníkmi v tých istých knihách, ktoré prípad ešte neeviduje
        if k not in zdroje and z.get("ucastnici") and z.get("svazek") in sv_ciele:
            zdroje[k] = K.zdroj(z, pracovna=False)
    najdene = []
    for z in zdroje.values():
        for u in z["ucastnici"]:
            if not sedi(u) or (rola and u.get("rola") != rola):
                continue
            if obec and fold(obec) not in fold(obec_ucastnika(z, u)):
                continue
            v = priradenia.get((z["ref"], u.get("id")))
            if v:
                st = v.get("stav") + (": " + ", ".join(v.get("kandidati", [])) if v.get("kandidati") else "")
            else:
                st = "neevidovaný v prípade" if z["ref"] in K.zdroje else "mimo prípadu (iný zápis v tej istej knihe)"
            najdene.append((z, u, st))
    najdene.sort(key=lambda t: (rok(t[0]["datum"]), str(t[0]["ref"]), str(t[1].get("id"))))
    filt = "".join(f" · {n} {h}" for n, h in (("rola", rola), ("obec", obec)) if h)
    out = [f"# Hľadanie „{meno}“ v prípade `{pid}`{filt}"]
    vsetky = sorted({a for alt in dotaz for a in alt})
    out.append(f"Tvary: {', '.join(vsetky)} (+ ženské prípony; varianty z prípadu – samy osebe totožnosť nedokazujú)")
    out.append("")
    if najdene:
        out += tabulka(najdene)
    else:
        out.append("**bez zhody v evidovaných výskytoch**")
    out += ["", "Hľadá sa len v zápisoch s evidovanými účastníkmi – prázdny výsledok nedokazuje, že meno v knihe nie je."]
    if not najdene:
        out += ["", "## Známe pokrytie"]
        for c in K.pr.get("pokrytie", []):
            out += pokrytie_ciela(c)
    print("\n".join(out))
    return 0


# ---------------------------------------------------------------- zápis účastníkov

def ucastnici(kluc, vstup, prepis=False):
    zaz = nacitaj_zaznamy()
    if kluc not in zaz:
        raise Chyba(f"zápis „{kluc}“ v data/zaznamy.json nie je (účastníkov pridávam len k existujúcemu zápisu)")
    try:
        with open(vstup, encoding="utf-8-sig") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        raise Chyba(f"{vstup} sa nedá prečítať: {e}")
    if isinstance(data, list):
        data = {"ucastnici": data}
    if not isinstance(data, dict) or not ({"ucastnici", "strana"} & set(data)) or set(data) - {"ucastnici", "strana"}:
        raise Chyba(f"{vstup}: očakávam zoznam účastníkov alebo objekt {{\"ucastnici\": […], \"strana\": \"…\"}}")
    nove = data.get("ucastnici", [])
    c = over_ucastnikov(nove, vstup)
    if c and not all("neexistujúceho účastníka" in x for x in c):
        raise Chyba("vstup má chyby:\n  " + "\n  ".join(c))
    stare = list(zaz[kluc].get("ucastnici") or [])
    podla_id = {u.get("id"): i for i, u in enumerate(stare)}
    spory, pridani, zmeneni = [], 0, 0
    for u in nove:
        i = podla_id.get(u["id"])
        if i is None:
            stare.append(u)
            podla_id[u["id"]] = len(stare) - 1
            pridani += 1
        elif stare[i] != u:
            rozdiel = sorted(k for k in set(stare[i]) | set(u) if stare[i].get(k) != u.get(k))
            if prepis:
                stare[i] = u
                zmeneni += 1
            else:
                spory.append(f"účastník „{u['id']}“ už je zapísaný inak (pole {', '.join(rozdiel)}): "
                             f"{json.dumps(stare[i], ensure_ascii=False)}")
    strana = data.get("strana")
    if strana is not None and zaz[kluc].get("strana") not in (None, strana) and not prepis:
        spory.append(f"strana je zapísaná ako „{zaz[kluc]['strana']}“, vstup má „{strana}“")
    if spory:
        raise Chyba(f"zápis „{kluc}“ – nič som nezmenil, vstup sa nezhoduje s tým, čo už je zapísané:\n  "
                    + "\n  ".join(spory) + "\n  (ID účastníkov ostávajú; ak je nové znenie správne: --prepis)")
    c = over_ucastnikov(stare, f"zápis {kluc}")
    if c:
        raise Chyba("po doplnení by boli účastníci chybní:\n  " + "\n  ".join(c))
    obj = {"klic": kluc, "ucastnici": stare}
    if strana is not None:
        obj["strana"] = strana
    if stare == (zaz[kluc].get("ucastnici") or []) and (strana is None or strana == zaz[kluc].get("strana")):
        print(f"data/zaznamy.json: {kluc} – bez zmeny")
        return 0
    path, text = zapis.nacti("zaznamy")
    try:
        text, _ = zapis.zapis_text("zaznamy", text, kluc, obj, True, False)
    except ValueError as e:
        raise Chyba(str(e))
    zapis.uloz(path, text)
    ponechani = len(stare) - len({u["id"] for u in nove})   # zapísaní skôr, vo vstupe neboli
    print(f"data/zaznamy.json: {kluc} – účastníci: pridaní {pridani}, zmenení {zmeneni}, ďalší ponechaní {ponechani}"
          + (f"; strana „{strana}“" if strana is not None else ""))
    return 0


def main():
    ap = argparse.ArgumentParser(prog="pripad.py", description="Prípady sporných totožností (ck-pedigree).",
                                 epilog="Podrobne: hlavička súboru tools/pripad.py.")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("prehlad", help="prehľad prípadu")
    p.add_argument("id")
    p = sub.add_parser("hladaj", help="hľadanie mena vo výskytoch")
    p.add_argument("id")
    p.add_argument("meno")
    p.add_argument("--rola", choices=ROLY)
    p.add_argument("--obec")
    p = sub.add_parser("kontrola", help="kontrola prípadov a účastníkov")
    p.add_argument("id", nargs="?")
    p = sub.add_parser("ucastnici", help="zápis účastníkov k jednému zápisu")
    p.add_argument("kluc")
    p.add_argument("vstup")
    p.add_argument("--prepis", action="store_true")
    a = ap.parse_args()
    try:
        if a.cmd == "prehlad":
            return prehlad(a.id)
        if a.cmd == "hladaj":
            return hladaj(a.id, a.meno, a.rola, a.obec)
        if a.cmd == "kontrola":
            return kontrola(a.id)
        if a.cmd == "ucastnici":
            return ucastnici(a.kluc, a.vstup, a.prepis)
        print(__doc__)
        return 2
    except Chyba as e:
        print(f"pripad: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    import sys as _sys_utf8
    for _s in (_sys_utf8.stdout, _sys_utf8.stderr):   # UTF-8 výstup aj na Windows (konzola cp1252, -I ignoruje PYTHONUTF8)
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
