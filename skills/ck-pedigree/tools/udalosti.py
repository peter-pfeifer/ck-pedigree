#!/usr/bin/env python3
"""Historické udalosti na stránke osoby (ck-pedigree).

Udalosti sú v jednom súbore data/historicke_udalosti.md: jedna tabuľka so stĺpcami ID, Od, Do, Udalosť,
Dôležitosť (1 = hlavná, ukáže sa hneď; 2 = podrobnejšia, po zaškrtnutí), Krajiny (kódy; prázdne = pre každého),
Kategória, Popis. Stĺpce sa čítajú podľa názvu v hlavičke tabuľky, nie podľa poradia.
Pre každú osobu nástroj určí roky života a vyberie udalosti, ktoré sa odohrali počas neho. Chýbajúci rok narodenia
odhadne podľa najstaršieho dieťaťa v línii (matka 20, otec 30 rokov pred jeho narodením), bez dieťaťa podľa sobáša či
najstaršej zmienky (25 rokov pred), inak z úmrtia (život 80 rokov); chýbajúci rok úmrtia = 80 rokov života. Udalosti s kódmi krajín ukáže len osobám, ktoré v niektorej z krajín žili.

Použitie (z koreňa projektu; Windows: python -I -X utf8 …):
  python3 -I tools/udalosti.py web                   – web/src/generated/udalosti.json (volá ho npm run data)
  python3 -I tools/udalosti.py osoba <číslo|slug>    – čo osoba uvidí a prečo práve tieto roky
  python3 -I tools/udalosti.py kontrola              – chyby v súbore (ID, roky, dôležitosť, krajiny, duplicity)
  python3 -I tools/udalosti.py id [--zapis]          – doplní ID udalostiam, ktoré ho nemajú
Bez --zapis nič nemení, len vypíše návrh. Voľba --projekt DIR = iný koreň projektu (testy).
Potrebuje web/src/data/site.json (vyrobí ho npm run data → export_web.py) a data/mista.json.
"""
import datetime
import json
import math
import os
import re
import sys
import unicodedata

for _s in (sys.stdout, sys.stderr):   # UTF-8 výstup aj na Windows bez -X utf8
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

DLZKA_ZIVOTA = 80    # odhad, keď nepoznáme rok narodenia alebo úmrtia (narodenie z úmrtia len bez dieťaťa)
DIETA_ROKOV = {"F": 20, "M": 30}   # matka / otec sa narodili asi toľko rokov pred najstarším dieťaťom v línii
SOBAS_ROKOV = 25     # sobáš (alebo najstaršia zmienka) asi 25 rokov po narodení
UHORSKO_DO = 1920    # miesto na Slovensku pred týmto rokom platí aj ako HU (Uhorsko)

SUBOR = os.path.join("data", "historicke_udalosti.md")
KRAJINY = {"CZ", "SK", "HU", "AT", "DE", "PR", "SN", "BY", "PL", "EU"}
DOLEZITOST = {"1": 1, "2": 2}
STLPCE = {
    "id": "id", "od": "od", "do": "do", "rok": "rok", "rok / obdobie": "rok",
    "udalosť": "nazov", "popis": "popis", "kontext": "popis", "kategória": "kategoria",
    "dôležitosť": "dolezitost", "priorita": "dolezitost", "krajiny": "krajiny", "relevancia": "krajiny",
    "zdroj": "zdroj",
}
ROK = re.compile(r"(?<!\d)(1[0-9]{3}|20[0-9]{2})(?!\d)")
KRAJINA_TEXT = [("CZ", r"\bČesko\b|\bCzechia\b"), ("SK", r"\bSlovensko\b|\bSlovakia\b"),
                ("HU", r"\bMagyarország\b|\bHungary\b|\bMaďarsko\b"), ("AT", r"\bÖsterreich\b|\bAustria\b|\bRakousko\b|\bRakúsko\b"),
                ("DE", r"\bDeutschland\b|\bGermany\b|\bNěmecko\b|\bNemecko\b"), ("PL", r"\bPolska\b|\bPoland\b|\bPolsko\b")]


# ---------- sady udalostí ----------

def _bunky(riadok):
    return [c.strip() for c in riadok.strip()[1:-1].split("|")]


def _je_oddelovac(riadok):
    return bool(re.match(r"^\s*\|(\s*:?-{3,}:?\s*\|)+\s*$", riadok))


def _cisty(text):
    t = text.replace("**", "")
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)     # [text](odkaz) → text
    t = re.sub(r"\s*\[\d+\](\[\d+\])*\s*$", "", t)     # odkazy na zdroje [1][2] na konci
    return re.sub(r"\s+", " ", t).strip()


def roky_bunky(text):
    """'1914–1918' → (1914, 1918); '1866' → (1866, 1866); '16. storočie' → (1501, 1600); inak None."""
    t = text.replace("**", "")
    ys = [int(x) for x in ROK.findall(t)]
    if not ys:
        m = re.search(r"(\d{1,2})\.\s*stor", t)
        if not m:
            return None
        n = int(m.group(1))
        return (n - 1) * 100 + 1, n * 100
    if re.search(r"\d{4}\s*[–-]\s*\d{4}", t):
        return ys[0], ys[-1]          # v poradí z bunky: obrátený rozsah nahlási kontrola
    return min(ys), min(ys)


class Subor:
    """Súbor udalostí: udalosti a poloha tabuľky (na doplnenie ID bez zmeny zvyšku súboru)."""

    def __init__(self, cesta):
        self.cesta = cesta
        with open(cesta, encoding="utf-8", newline="") as fh:
            self.text = fh.read()
        self.nl = "\r\n" if "\r\n" in self.text else "\n"
        self.riadky = self.text.split(self.nl)
        self.chyby, self.udalosti = [], []
        self.hlavicka = self.oddelovac = None
        self.data = []          # indexy riadkov s udalosťami
        self.stlpce = {}        # pole → index stĺpca
        self.nezname = []       # názvy stĺpcov, ktoré nástroj nepozná
        self._citaj()

    def _citaj(self):
        r = self.riadky
        for j in range(len(r) - 1):
            if r[j].lstrip().startswith("|") and _je_oddelovac(r[j + 1]):
                mapa, nezname = {}, []
                for k, nazov in enumerate(_bunky(r[j])):
                    pole = STLPCE.get(re.sub(r"\s+", " ", nazov.replace("*", "")).strip().lower())
                    if pole and pole not in mapa:
                        mapa[pole] = k
                    elif not pole:
                        nezname.append(nazov)
                if "nazov" in mapa:
                    self.hlavicka, self.oddelovac, self.stlpce, self.nezname = j, j + 1, mapa, nezname
                    break
        if self.hlavicka is None:
            self.chyby.append("nenašiel som tabuľku so stĺpcom „Udalosť“")
            return
        for k in ("dolezitost",):
            if k not in self.stlpce:
                self.chyby.append("tabuľka nemá stĺpec „Dôležitosť“")
        for j in range(self.oddelovac + 1, len(r)):
            if not r[j].lstrip().startswith("|"):
                break
            self.data.append(j)
            self.udalosti.append(self._udalost(j))

    def _bunka(self, cells, pole):
        k = self.stlpce.get(pole)
        return cells[k] if k is not None and k < len(cells) else ""

    def _udalost(self, j):
        cells = _bunky(self.riadky[j])
        b = lambda pole: self._bunka(cells, pole)
        e = dict(riadok=j + 1, id=b("id").strip(), nazov=_cisty(b("nazov")), popis=_cisty(b("popis")),
                 kategoria=_cisty(b("kategoria")), zdroj=_cisty(b("zdroj")), chyby=[])
        if len(cells) != len(_bunky(self.riadky[self.hlavicka])):
            e["chyby"].append(f"{len(cells)} stĺpcov namiesto {len(_bunky(self.riadky[self.hlavicka]))}")
        if "od" in self.stlpce:
            od = roky_bunky(b("od"))
            do = roky_bunky(b("do")) if b("do").strip() else od
            roky = (od[0], do[1]) if od and do else None
        else:
            roky = roky_bunky(b("rok"))
        if roky:
            e["od"], e["do"] = roky
            if e["od"] > e["do"]:
                e["chyby"].append(f"začiatok {e['od']} je po konci {e['do']}")
        else:
            e["od"] = e["do"] = None
            e["chyby"].append(f"nečitateľný rok „{b('od') or b('rok')}“")
        d = b("dolezitost").replace("*", "").strip()
        e["dolezitost"] = DOLEZITOST.get(d)
        if e["dolezitost"] is None:
            e["chyby"].append(f"dôležitosť musí byť 1 alebo 2 (je „{d}“)")
        e["krajiny"] = [x.strip().upper() for x in b("krajiny").split(",") if x.strip()]
        zle = [x for x in e["krajiny"] if x not in KRAJINY]
        if zle:
            e["chyby"].append(f"neznámy kód krajiny {', '.join(zle)} (známe: {', '.join(sorted(KRAJINY))})")
        if not e["nazov"]:
            e["chyby"].append("prázdny názov udalosti")
        return e

    def dopln_id(self, hodnoty):
        """Doplní ID (index riadku → ID); chýbajúci stĺpec ID pridá na začiatok. Zvyšok súboru sa nemení."""
        r = self.riadky
        if "id" in self.stlpce:
            k = self.stlpce["id"]
            for j, h in hodnoty.items():
                cells = _bunky(r[j])
                if not cells[k]:
                    cells[k] = h
                    r[j] = "| " + " | ".join(cells) + " |"
        else:
            r[self.hlavicka] = "| ID " + r[self.hlavicka].lstrip()
            r[self.oddelovac] = "|---" + r[self.oddelovac].lstrip()
            for j in self.data:
                r[j] = f"| {hodnoty.get(j, '')} " + r[j].lstrip()
        with open(self.cesta, "w", encoding="utf-8", newline="") as fh:
            fh.write(self.nl.join(r))


def nacitaj_subor(root):
    cesta = os.path.join(root, SUBOR)
    return Subor(cesta) if os.path.exists(cesta) else None


def _bez_diakritiky(t):
    return "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))


def navrhni_id(e, pouzite):
    slova = re.findall(r"[a-z0-9]+", _bez_diakritiky(e["nazov"]).lower())
    vyber = []
    for w in slova[:5]:                       # najviac 5 slov a ~40 znakov, nikdy nie polovica slova
        if vyber and len("-".join(vyber + [w])) > 40:
            break
        vyber.append(w)
    zaklad = f"{e['od']}-" + "-".join(vyber)
    kand, n = zaklad, 2
    while kand in pouzite:
        kand, n = f"{zaklad}-{n}", n + 1
    pouzite.add(kand)
    return kand


# ---------- osoby: roky života ----------

def _roky(text):
    return [int(x) for x in ROK.findall(text)]


def _koniec(r, rest):
    low = rest.strip().lower()
    ys = _roky(rest)
    if not ys:                       # „asi 1801–?“, „1789–“
        return
    if re.search(r"\bpo\b", low):
        r["doklady"].append(ys[-1])
    else:
        r["d"], r["d_pred"] = ys[-1], bool(re.search(r"před|pred", low))
        r["d_asi"] = "(?)" in rest or bool(re.match(r"(asi|~|≈|cca)", low))


def rozober_y(y):
    """Pole y z osoby: narodenie, úmrtie, sobáše a roky, keď osoba preukázateľne žila („doklady“)."""
    r = dict(b=None, b_asi=False, d=None, d_asi=False, d_pred=False, sobase=[], doklady=[])
    y = (y or "").strip()
    ys = _roky(y)
    if not ys:
        return r
    low = y.lower()
    if y.startswith("*"):
        r["b"] = ys[0]
        r["b_asi"] = bool(re.match(r"^\*\s*(asi|~|≈|cca)", low)) or bool(re.match(r"^\*\s*\d{4}\s*\(\?\)", y))
        if "–" in y:
            _koniec(r, y.split("–", 1)[1])
    elif y.startswith("†"):
        if re.search(r"\bpo\b", low):
            r["doklady"].append(ys[-1])
        else:
            r["d"], r["d_pred"] = ys[-1], bool(re.search(r"před|pred", low))
            r["d_asi"] = len(ys) > 1 or "/" in y or "(?)" in y
    elif y[0] in "×∞":
        r["sobase"].append(ys[0])
        m = re.search(r"†\s*(\d{4})", y)
        if m:
            r["d"], r["d_asi"] = int(m.group(1)), "(?)" in y
        m = re.search(r"žij\w*\s+(\d{4})|žil\w*\s+(\d{4})", low)
        if m:
            r["doklady"].append(int(m.group(1) or m.group(2)))
    else:
        m = re.match(r"^(asi\s+|≈\s*|~\s*|cca\s+)?(\d{4})\s*(\(\?\))?\s*(?:[–-]\s*(.*))?$", y)
        if m and m.group(4) is not None:
            r["b"], r["b_asi"] = int(m.group(2)), bool(m.group(1) or m.group(3))
            _koniec(r, m.group(4))
        else:                        # samotný rok, „děti 1663–1672“, „žil 1707“ = roky zmienok
            r["doklady"] += ys
    return r


ZNAK = re.compile(r"^(\*|†|×|∞|⚭|pokřt\w*|pokrst\w*|pohřb\w*|pochov\w*)\s*(.*)$", re.I)


def _druh(znak):
    z = znak.lower()
    if z == "*":
        return "narodenie"
    if z.startswith(("pokřt", "pokrst")):
        return "krst"
    if z == "†":
        return "umrtie"
    if z.startswith(("pohřb", "pochov")):
        return "pohreb"
    return "sobas"


def rozober(p):
    """Roky zo y, doplnené z hornej časti stránky (top = narodenie, sobáše, úmrtie z faktov)."""
    r = rozober_y(p.get("y"))
    for t in p.get("top") or []:
        m = ZNAK.match(t.strip())
        if not m:
            continue
        druh, rest = _druh(m.group(1)), m.group(2)
        ys, low = _roky(rest), rest.lower()
        if not ys:
            continue
        if druh in ("narodenie", "krst"):
            if r["b"] is None:
                r["b"], r["b_asi"] = ys[0], bool(re.match(r"(asi|kolem|okolo|cca|~|≈)", low))
        elif druh in ("umrtie", "pohreb"):
            if re.match(r"po\b", low):
                r["doklady"].append(ys[-1])
            elif r["d"] is None:
                r["d"], r["d_pred"] = ys[-1], bool(re.match(r"(před|pred)\b", low))
                r["d_asi"] = bool(re.match(r"(asi|mezi|medzi|kolem|okolo)", low))
        else:
            r["sobase"].append(ys[0])
    return r


def zijuca(p):
    note = p.get("note")
    return isinstance(note, str) and bool(re.match(r"^\s*Žij", note))


def deti_v_linii(p):
    deti = list(p.get("children") or [])
    if p.get("child") and p["child"] not in deti:
        deti.append(p["child"])
    return deti


def roky_pred_dietatom(p):
    return DIETA_ROKOV.get(p.get("sex"), DIETA_ROKOV["M"])


def _tvar_rokov(n):
    return "rok" if n == 1 else "roky" if 2 <= n <= 4 else "rokov"


def pocet(n, jeden, dva, vela):
    """Slovenský tvar podľa počtu: 1 / 2–4 / 0 a 5+ (1 udalosť, 2 udalosti, 5 udalostí)."""
    return f"{n} " + (jeden if n == 1 else dva if 2 <= n <= 4 else vela)


def zivot(p, people, teraz):
    """Interval života osoby s označením, čo je odhad. None = nedá sa určiť (sekcia sa nezobrazí)."""
    r = rozober(p)
    b, d = r["b"], r["d"]
    dok = sorted(r["sobase"] + r["doklady"])
    z = dict(od=b, do=None, od_odhad=False, do_odhad=False, od_asi=r["b_asi"], do_asi=r["d_asi"],
             zaklad="znamy", zaklad_rok=None, zaklad_osoba=None, do_pred=None, zijuca=False)
    if b is None:
        kand = []
        deti = sorted((rozober(people[c])["b"], c) for c in deti_v_linii(p)
                      if c in people and rozober(people[c])["b"] is not None)
        if deti:            # dieťa má prednosť pred úmrtím: rodič nemal pri jeho narodení 70 rokov len preto, že skoro zomrel
            kand.append((deti[0][0] - roky_pred_dietatom(p), "dieta", deti[0][0], deti[0][1]))
        elif d is not None:
            kand.append((d - DLZKA_ZIVOTA, "bez_narodenia", d, None))
        if r["sobase"]:
            kand.append((min(r["sobase"]) - SOBAS_ROKOV, "sobas", min(r["sobase"]), None))
        if r["doklady"]:
            kand.append((min(r["doklady"]) - SOBAS_ROKOV, "zmienka", min(r["doklady"]), None))
        if not kand:
            return None
        od, zaklad, zrok, zos = min(kand, key=lambda k: k[0])
        z.update(od=od, od_odhad=True, zaklad=zaklad, zaklad_rok=zrok, zaklad_osoba=zos)
    if d is not None and not r["d_pred"]:
        z["do"] = d
    elif zijuca(p) and d is None:
        z.update(do=teraz, zijuca=True)
    else:
        hranica = d if r["d_pred"] else None
        odhad = z["od"] + DLZKA_ZIVOTA
        if dok:
            odhad = max(odhad, dok[-1])
        if hranica is not None and odhad >= hranica:
            z.update(do=hranica, do_pred=hranica)
        else:
            z.update(do=min(odhad, teraz), do_odhad=True, do_pred=hranica)
            if z["zaklad"] == "znamy":
                z["zaklad"] = "bez_umrtia"
    z["text"] = _interval_text(z)
    z["poznamka"] = _poznamka(z, p, people)
    return z


def _interval_text(z):
    od = ("asi " if z["od_odhad"] or z["od_asi"] else "") + str(z["od"])
    if z["zijuca"]:
        do = "dnes"
    elif z["do_pred"] and not z["do_odhad"]:
        do = f"pred {z['do']}"
    else:
        do = ("asi " if z["do_odhad"] or z["do_asi"] else "") + str(z["do"])
    return f"{od} – {do}"


def _poznamka(z, p, people):
    zena = p.get("sex") == "F"
    casti = []
    if z["od_odhad"]:
        if z["zaklad"] == "bez_narodenia":
            casti.append(f"Rok narodenia nepoznáme, rátame s {DLZKA_ZIVOTA} rokmi života.")
        elif z["zaklad"] == "dieta":
            c = people.get(z["zaklad_osoba"], {})
            viac = sum(1 for x in deti_v_linii(p) if x in people and rozober(people[x])["b"] is not None) > 1
            kto = ("najstaršej dcéry" if viac else "dcéry") if c.get("sex") == "F" else ("najstaršieho syna" if viac else "syna")
            casti.append(f"Rok narodenia odhadujeme asi {roky_pred_dietatom(p)} rokov pred narodením {kto} "
                         f"({c.get('name', '')}, {z['zaklad_rok']}).")
        elif z["zaklad"] == "sobas":
            casti.append(f"Rok narodenia odhadujeme asi {SOBAS_ROKOV} rokov pred sobášom ({z['zaklad_rok']}).")
        elif z["zaklad"] == "zmienka":
            casti.append(f"Rok narodenia odhadujeme asi {SOBAS_ROKOV} rokov pred najstaršou zmienkou "
                         f"v prameňoch ({z['zaklad_rok']}).")
    if z["do_odhad"]:
        pred = f" ({'zomrela' if zena else 'zomrel'} pred rokom {z['do_pred']})" if z["do_pred"] else ""
        if z["zaklad"] == "bez_narodenia":
            pass                                            # „rátame s 80 rokmi“ už zaznelo
        else:
            casti.append(f"Rok úmrtia nepoznáme{pred}, rátame s {DLZKA_ZIVOTA} rokmi života.")
    elif z["do_pred"]:
        casti.append(f"{'Zomrela' if zena else 'Zomrel'} pred rokom {z['do_pred']}.")
    return " ".join(casti)


def vek_text(rok, z):
    if rok < z["od"]:
        return "od narodenia"
    if rok == z["od"]:
        return "v roku narodenia"
    n = rok - z["od"]
    return ("asi " if z["od_odhad"] or z["od_asi"] else "") + f"{n} {_tvar_rokov(n)}"


MILNIK = {"narodenie": ("narodil sa", "narodila sa"), "krst": ("pokrstený", "pokrstená"),
          "umrtie": ("zomrel", "zomrela"), "pohreb": ("pochovaný", "pochovaná"), "sobas": ("sobáš", "sobáš")}


def milniky(p, people=None):
    """Narodenie, sobáše, úmrtie osoby (z hornej časti stránky) a narodenie jej dieťaťa v línii (nie všetkých detí)."""
    out = []
    for t in p.get("top") or []:
        m = ZNAK.match(t.strip())
        if not m:
            continue
        ys = _roky(m.group(2))
        if not ys:
            continue
        druh = _druh(m.group(1))
        out.append(dict(rok=ys[0], m=MILNIK[druh][p.get("sex") == "F"], text=m.group(2).strip(), _druh=druh))
    for c in deti_v_linii(p):
        dieta = (people or {}).get(c)
        if not dieta:
            continue
        r = rozober(dieta)
        if r["b"] is None:
            continue
        text = ("asi " if r["b_asi"] else "") + str(r["b"])
        for t in dieta.get("top") or []:            # presný dátum a miesto z hornej časti stránky dieťaťa
            m = ZNAK.match(t.strip())
            if m and _druh(m.group(1)) in ("narodenie", "krst") and _roky(m.group(2)):
                text = m.group(2).strip()
                break
        kto = "narodila sa dcéra" if dieta.get("sex") == "F" else "narodil sa syn"
        out.append(dict(rok=r["b"], m=kto, text=text, slug=c, meno=dieta.get("name", ""), _druh="dieta"))
    return out


DATUM = re.compile(r"^\s*(?:asi\s+)?(\d{1,2})\.\s*(\d{1,2})\.\s*(1[0-9]{3}|20[0-9]{2})\b")


def presny_datum(text):
    """(rok, mesiac, deň) z textu, ktorý začína celým dátumom („3. 3. 1715 Vymyslov“); inak None."""
    m = DATUM.match(text or "")
    if not m:
        return None
    try:
        datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None
    return int(m.group(3)), int(m.group(2)), int(m.group(1))


def datum_narodenia(p):
    """Celý dátum narodenia (alebo krstu) osoby z hornej časti stránky, ak ho poznáme."""
    for t in p.get("top") or []:
        m = ZNAK.match(t.strip())
        if m and _druh(m.group(1)) in ("narodenie", "krst"):
            return presny_datum(m.group(2))
    return None


def vek_milnika(x, z, p):
    """Vek osoby pri jej míľniku (narodenie dieťaťa, sobáš, úmrtie, pohreb) – pri vlastnom narodení a krste nie.
    Keď poznáme celý dátum narodenia aj míľnika, vek je presný; inak podľa rokov (s „asi“ pri odhadnutom narodení)."""
    if x.get("_druh") in ("narodenie", "krst"):
        return None
    a, b = datum_narodenia(p), presny_datum(x.get("text"))
    if a and b and not z["od_odhad"] and not z["od_asi"]:
        n = b[0] - a[0] - ((b[1], b[2]) < (a[1], a[2]))
        if n < 0:
            return None
        return "menej ako rok" if n == 0 else f"{n} {_tvar_rokov(n)}"
    if x["rok"] < z["od"]:
        return None
    return vek_text(x["rok"], z)


# ---------- miesta a krajiny ----------

def krajiny_miest(mista):
    """Názov miesta → kód krajiny (z adresy OSM / dotazu; inak podľa najbližšieho miesta do 60 km)."""
    zname, nezname = {}, []
    for meno, v in mista.items():
        t = " ".join(str(v.get(x, "")) for x in ("osm", "dotaz"))
        kody = [k for k, rx in KRAJINA_TEXT if re.search(rx, t)]
        (zname.__setitem__(meno, kody[0]) if len(kody) == 1 else nezname.append(meno))
    for meno in nezname:
        v = mista[meno]
        if v.get("lat") is None or v.get("lon") is None:
            continue
        naj = None
        for m2, kod in zname.items():
            w = mista[m2]
            if w.get("lat") is None:
                continue
            dx = (v["lon"] - w["lon"]) * 111.3 * math.cos(math.radians(v["lat"]))
            dist = math.hypot(dx, (v["lat"] - w["lat"]) * 111.3)
            if dist <= 60 and (naj is None or dist < naj[0]):
                naj = (dist, kod)
        if naj:
            zname[meno] = naj[1]
    return zname


def krajiny_osob(site, mista):
    kraj = krajiny_miest(mista)
    out = {}
    for pl in site.get("places", []):
        kod = kraj.get(pl.get("name"))
        if not kod:
            continue
        for ln in pl.get("lines", []):
            for s in ln.get("people", []):
                out.setdefault(s, set()).add(kod)
    return out


def relevantna(e, kody):
    if not e["krajiny"] or "EU" in e["krajiny"] or not kody:
        return True
    k = set(kody)
    if "SK" in k and e["od"] < UHORSKO_DO:
        k.add("HU")
    return bool(k & set(e["krajiny"]))


# ---------- výber udalostí pre osobu ----------

def platne_udalosti(subor):
    """Udalosti bez chýb a s ID (chybné riadky vypíše kontrola, na web nejdú)."""
    if subor is None:
        return []
    ids, out = set(), []
    for e in subor.udalosti:
        if e["chyby"] or not e["id"] or e["id"] in ids:
            continue
        ids.add(e["id"])
        out.append(e)
    return out


def vyber(p, z, udalosti, kody, people=None):
    """Všetky udalosti počas života osoby a jej míľniky (narodenie, sobáše, úmrtie, narodenie dieťaťa v línii),
    zoradené podľa roku."""
    vnutri = [e for e in udalosti if e["od"] <= z["do"] and e["do"] >= z["od"] and relevantna(e, kody)]
    polozky = [dict(x, _k=(x["rok"], 0, 0)) for x in milniky(p, people) if z["od"] <= x["rok"] <= z["do"] + 1]
    for x in polozky:
        vek = vek_milnika(x, z, p)
        if vek:
            x["vek"] = vek
        del x["_druh"]
    polozky += [dict(id=e["id"], vek=vek_text(e["od"], z), _k=(e["od"], 1, e["dolezitost"])) for e in vnutri]
    polozky.sort(key=lambda x: x["_k"])
    for x in polozky:
        del x["_k"]
    return polozky


def nacitaj_projekt(root):
    with open(os.path.join(root, "web", "src", "data", "site.json"), encoding="utf-8") as fh:
        site = json.load(fh)
    mista = {}
    cesta = os.path.join(root, "data", "mista.json")
    if os.path.exists(cesta):
        with open(cesta, encoding="utf-8") as fh:
            mista = json.load(fh)
    return site, mista


def _pocty(polozky, dol):
    pocty = {"1": 0, "2": 0}
    for x in polozky:
        if "id" in x:
            pocty[str(dol[x["id"]])] += 1
    return pocty


def vypocitaj(root, teraz=None):
    teraz = teraz or datetime.date.today().year
    subor = nacitaj_subor(root)
    site, mista = nacitaj_projekt(root)
    people = site.get("people", {})
    udalosti = platne_udalosti(subor)
    dol = {e["id"]: e["dolezitost"] for e in udalosti}
    kody = krajiny_osob(site, mista)
    osoby, bez = {}, []
    for slug, p in people.items():
        z = zivot(p, people, teraz)
        if z is None or z["od"] > z["do"]:
            bez.append(slug)
            continue
        polozky = vyber(p, z, udalosti, kody.get(slug, set()), people)
        if not any("id" in x for x in polozky):
            bez.append(slug)
            continue
        osoby[slug] = dict(zivot={k: z[k] for k in ("od", "do", "text", "poznamka", "zaklad")},
                           krajiny=sorted(kody.get(slug, set())), pocty=_pocty(polozky, dol), polozky=polozky)
    pouzite = {x["id"] for o in osoby.values() for x in o["polozky"] if "id" in x}
    out = dict(verzia=2,
               udalosti={e["id"]: dict(od=e["od"], do=e["do"], nazov=e["nazov"], popis=e["popis"],
                                       kategoria=e["kategoria"], dolezitost=e["dolezitost"])
                         for e in udalosti if e["id"] in pouzite},
               osoby=osoby)
    return out, subor, bez


# ---------- príkazy ----------

def prikaz_web(root):
    out_path = os.path.join(root, "web", "src", "generated", "udalosti.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    if not os.path.exists(os.path.join(root, "web", "src", "data", "site.json")):
        print("udalosti: chýba web/src/data/site.json – najprv export_web.py; zapisujem prázdny súbor")
        out, subor, bez = dict(verzia=2, udalosti={}, osoby={}), None, []
    else:
        out, subor, bez = vypocitaj(root)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    if subor is None:
        print(f"historické udalosti: súbor {SUBOR} nie je – sekcia na stránkach osôb sa nezobrazí")
        return 0
    zle = len(subor.chyby) + len(subor.udalosti) - len(platne_udalosti(subor))   # chyby, bez ID, opakované ID
    print(f"historické udalosti: {pocet(len(out['udalosti']), 'udalosť', 'udalosti', 'udalostí')}; so sekciou "
          f"{pocet(len(out['osoby']), 'osoba', 'osoby', 'osôb')}, bez sekcie {len(bez)}"
          + (f"; POZOR: {pocet(zle, 'chybný riadok nie je', 'chybné riadky nie sú', 'chybných riadkov nie je')} "
             "na webe – udalosti.py kontrola" if zle else ""))
    return 0


def _najdi_osobu(people, kto):
    if kto in people:
        return kto
    if kto.isdigit():
        for s, p in people.items():
            if p.get("k") == int(kto):
                return s
    hity = [s for s, p in people.items() if kto.lower() in p.get("name", "").lower()]
    return hity[0] if len(hity) == 1 else None


def prikaz_osoba(root, kto):
    site, mista = nacitaj_projekt(root)
    people = site["people"]
    slug = _najdi_osobu(people, kto)
    if not slug:
        print(f"osobu „{kto}“ som nenašiel (číslo, slug alebo jednoznačná časť mena)")
        return 1
    p = people[slug]
    z = zivot(p, people, datetime.date.today().year)
    print(f"{p.get('k')} {p['name']} ({slug}) · y = „{p.get('y', '')}“ · hore: {' | '.join(p.get('top') or [])}")
    if z is None:
        print("Roky života sa nedajú určiť ani odhadnúť – sekcia sa nezobrazí.")
        return 0
    kody = krajiny_osob(site, mista).get(slug, set())
    print(f"Život: {z['text']} (základ: {z['zaklad']}) · krajiny: {', '.join(sorted(kody)) or 'nezistené (ukážu sa všetky)'}")
    if z["poznamka"]:
        print("Poznámka na stránke: " + z["poznamka"])
    udalosti = {e["id"]: e for e in platne_udalosti(nacitaj_subor(root))}
    polozky = vyber(p, z, list(udalosti.values()), kody, people)
    pocty = _pocty(polozky, {k: e["dolezitost"] for k, e in udalosti.items()})
    print(f"\nUdalosti: {pocet(pocty['1'], 'hlavná', 'hlavné', 'hlavných')} (vidno hneď) + "
          f"{pocet(pocty['2'], 'podrobnejšia', 'podrobnejšie', 'podrobnejších')} (po zaškrtnutí); * = podrobnejšia")
    for x in polozky:
        if "m" in x:
            print(f"  {x['rok']}        ● {x['m']} – " + (f"{x['meno']}, " if x.get("meno") else "") + x["text"]
                  + (f"  [{x['vek']}]" if x.get("vek") else ""))
        else:
            e = udalosti[x["id"]]
            roky = f"{e['od']}–{e['do']}" if e["do"] > e["od"] else str(e["od"])
            print(f"  {roky:11} {'*' if e['dolezitost'] == 2 else ' '} {e['nazov'][:70]}  [{x['vek']}]")
    return 0


def _tokeny(nazov):
    stop = {"vznik", "zaciatok", "koniec", "proti", "medzi", "podla", "rozsirenie", "strednej", "europe", "europy",
            "ktora", "ktory", "ktore", "jeho", "jej", "nove", "novy", "nova", "dalsie", "prvy", "prva", "prve"}
    slova = re.findall(r"[a-z0-9]+", _bez_diakritiky(nazov).lower())
    return {w[:5] for w in slova if len(w) >= 4 and w not in stop}


def mozne_duplicity(udalosti):
    """Dvojice udalostí s rovnakým rokom začiatku a podobným názvom – na kontrolu, či nejde o tú istú."""
    pary = []
    for i, a in enumerate(udalosti):
        for b in udalosti[i + 1:]:
            if a["od"] is None or a["od"] != b["od"]:
                continue
            ta, tb = _tokeny(a["nazov"]), _tokeny(b["nazov"])
            if ta and tb and len(ta & tb) / min(len(ta), len(tb)) > 0.5:
                pary.append((a, b))
    return pary


def prikaz_id(root, zapis):
    subor = nacitaj_subor(root)
    if subor is None:
        print(f"Súbor {SUBOR} nie je.")
        return 1
    pouzite = {e["id"] for e in subor.udalosti if e["id"]}
    hodnoty = {e["riadok"] - 1: navrhni_id(e, pouzite) for e in subor.udalosti if not e["id"] and e["od"]}
    if not hodnoty:
        print("Všetky udalosti majú ID.")
        return 0
    print(f"{pocet(len(hodnoty), 'udalosť', 'udalosti', 'udalostí')} bez ID: " + ", ".join(hodnoty.values()))
    if zapis:
        subor.dopln_id(hodnoty)
        print(f"zapísané do {SUBOR}")
    else:
        print("Nič som nezapísal. Zápis: udalosti.py id --zapis")
    return 0


def prikaz_kontrola(root):
    subor = nacitaj_subor(root)
    if subor is None:
        print(f"udalosti.py: súbor {SUBOR} nie je – nič na kontrolu")
        return 0
    chyby, upoz, ids = [], [], {}
    chyby += [f"{SUBOR}: {c}" for c in subor.chyby]
    if subor.nezname:
        upoz.append(f"{SUBOR}: neznáme stĺpce (nástroj ich nečíta): {', '.join(subor.nezname)}")
    for e in subor.udalosti:
        kde = f"{SUBOR}:{e['riadok']}"
        chyby += [f"{kde}: {c}" for c in e["chyby"]]
        if not e["id"]:
            chyby.append(f"{kde}: chýba ID (udalosti.py id --zapis)")
        elif e["id"] in ids:
            chyby.append(f"{kde}: ID {e['id']} je už na riadku {ids[e['id']]}")
        else:
            ids[e["id"]] = e["riadok"]
    for a, b in mozne_duplicity([e for e in subor.udalosti if not e["chyby"]]):
        upoz.append(f"možno tá istá udalosť dvakrát: riadok {a['riadok']} „{a['nazov'][:50]}“ ~ "
                    f"riadok {b['riadok']} „{b['nazov'][:50]}“")
    if os.path.exists(os.path.join(root, "web", "src", "data", "site.json")):
        site, _ = nacitaj_projekt(root)
        teraz = datetime.date.today().year
        for slug, p in site["people"].items():
            z = zivot(p, site["people"], teraz)
            if z and z["od"] > z["do"]:
                upoz.append(f"osoba {p.get('k')} {p['name']}: koniec života {z['do']} je pred začiatkom {z['od']}")
    for c in chyby:
        print("CHYBA: " + c)
    for u in upoz:
        print("UPOZORNENIE: " + u)
    print(f"udalosti.py: {pocet(len(chyby), 'chyba', 'chyby', 'chýb')}, "
          f"{pocet(len(upoz), 'upozornenie', 'upozornenia', 'upozornení')} "
          f"({pocet(len(subor.udalosti), 'udalosť', 'udalosti', 'udalostí')})")
    return 1 if chyby else 0


def main(argv):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if "--projekt" in argv:
        i = argv.index("--projekt")
        root = os.path.abspath(argv[i + 1])
        del argv[i:i + 2]
    zapis = "--zapis" in argv
    args = [a for a in argv if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 2
    cmd = args[0]
    if cmd == "web":
        return prikaz_web(root)
    if cmd == "osoba" and len(args) > 1:
        return prikaz_osoba(root, " ".join(args[1:]))
    if cmd == "kontrola":
        return prikaz_kontrola(root)
    if cmd == "id":
        return prikaz_id(root, zapis)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
