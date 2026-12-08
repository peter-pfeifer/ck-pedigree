#!/usr/bin/env python3
"""Ochrana žijúcich osôb – spoločné pravidlo.

Rozpozná, kto je chránený, kto je dieťa do 18 rokov a o kom sa nedá rozhodnúť (kontrola.py, --zijuci), a pripraví
dáta pre web: chránená osoba len s menom a rokom narodenia, bez faktov, poznámok, zhrnutia, textu a zápisov
(export_web.py, ocisti_web). Zápis, ktorý cituje len chránená osoba, a fotka len s chránenými osobami na web nejdú.
Voľný text (denník, dotazy, príbeh, zaujímavosti, ISSUES, hypotézy, texty iných osôb) sa NEPREPISUJE – kontrola
--zijuci vypíše, kde sa v ňom meno chránenej osoby objavuje. GEDCOM sa týmto nastavením neriadi.

Výnimka v režime plna: poznámka osoby (alebo text bočnej osoby) začína „Celé údaje – súhlas <kto, dátum>“.
Deti do 18 rokov sa chránia vždy, aj s výnimkou.

Nastavenie v data/web.json:  "ochrana_zijucich": "vypnuta" | "plna" | "vyberova"
  vypnuta   – web ukáže všetko (chýbajúce nastavenie = vypnuta); deti do 18 rokov sa chránia vždy
  plna      – chránená osoba so značkou „Žijúci…“ alebo narodená pred menej ako 100 rokmi bez známeho úmrtia
  vyberova  – chránené len osoby so značkou „Žijúci…“ (poznámka osoby, začiatok textu bočnej osoby)
GEDCOM sa týmto nastavením neriadi (ged_export.py má vlastné voľby).

Rok narodenia sa berie len za „*“ (pri „* asi 1700–1715“ neskorší rok) alebo ako prvý rok rozpätia „A–B“ v poli y
a v zátvorke za menom bočnej osoby; roky za ×, ∞, „svedok“ a iné sa neberú. „†“ kdekoľvek = zomrel. Záznam s viacerými
osobami („X (* 1766) a Y (* 1770)“) sa chráni, ak vyhovie ktorákoľvek. Rok bez znaku („(1926)“) = nejasné.
Slová v texte („žije“, „býva“) sa nepoužívajú.

Samostatne: python3 -I tools/zijuci.py  – vypíše celý rozbor (to isté ako kontrola.py --zijuci).
"""
import datetime, json, os, re, sys, unicodedata

REZIMY = ("vypnuta", "plna", "vyberova")
ZNACKA = ("žijúci", "žijúca", "žijúce", "žijící", "žijíci")
LIVING_YEARS, CHILD_YEARS = 100, 18
VYNIMKA = ("celé údaje",)   # poznámka „Celé údaje – súhlas <kto, dátum>“ = výnimka v režime plna
DIETA_BEZ_ROKU_OD = 1960     # bočná osoba bez roku pri osobe narodenej po tomto roku môže byť dieťa
ROK = r"(1[0-9]\d\d|20\d\d)"
POMLCKA = r"\s*[–—-]\s*"


def nastavenie(cfg):
    """(režim, chyba). Chýbajúce nastavenie = ('vypnuta', None); zlé = (None, text chyby)."""
    if not isinstance(cfg, dict) or "ochrana_zijucich" not in cfg:
        return "vypnuta", None
    r = cfg["ochrana_zijucich"]
    if isinstance(r, str):   # „plná“ = „plna“
        r = unicodedata.normalize("NFKD", r).encode("ascii", "ignore").decode().strip().lower()
    if not isinstance(r, str) or r not in REZIMY:
        return None, (f"web.json „ochrana_zijucich“: {json.dumps(r, ensure_ascii=False)} – povolené je len "
                      + ", ".join(f"„{x}“" for x in REZIMY))
    return r.strip(), None


def _text(note):
    if isinstance(note, str):
        return note
    if isinstance(note, (list, tuple)):
        return " ".join(_text(x) for x in note)
    return ""


def ma_znacku(text):
    return _text(text).strip().lower().startswith(ZNACKA)


def roky_narodenia(text):
    """Roky narodenia v texte: za „*“ (pri rozpätí za „*“ neskorší) a prvý rok rozpätia „(A–B)“ bez znaku."""
    out = []
    for m in re.finditer(r"\*\s*([^*†×∞;,)]{0,30})", text):
        ys = [int(y) for y in re.findall(r"(?<!\d)" + ROK + r"(?!\d)", m.group(1))]
        if ys:
            # „* 1684 ? (krst 1690)“ – rozpätie/alternatíva len v tesnej blízkosti: berieme roky do prvej medzery za rokom
            near = re.match(r"\s*(?:asi|cca|okolo|~|≈|pred|po)?\s*(?:[\dIVXivx]{1,4}[./]\s*){0,2}" + ROK
                            + r"(?:" + POMLCKA + ROK + r")?", m.group(1))
            if near:
                ys = [int(y) for y in near.groups() if y]
            out.append(max(ys))
    for m in re.finditer(r"\(\s*(?:asi\s*)?" + ROK + POMLCKA + r"(?:asi\s*)?" + ROK + r"\s*\)", text):
        out.append(int(m.group(1)))
    return out


def zomrel(text):
    return "†" in text or bool(re.search(r"\(\s*(?:asi\s*)?" + ROK + POMLCKA + r"(?:asi\s*)?" + ROK + r"\s*\)", text))


def rok_bez_znaku(text):
    """„(1926)“ – rok v zátvorke bez *, † a rozpätia: nevieme, či je to narodenie."""
    return bool(re.search(r"\(\s*" + ROK + r"\s*\)", text))


def osoba_P(k, p):
    """Údaje priameho predka: (značka, roky narodenia, zomrel, rok bez znaku)."""
    y = (p.get("y") or "").strip()
    ys = []
    m = re.match(r"^(?:asi\s*|cca\s*|~)?" + ROK + r"(?:" + POMLCKA + r"|\s*$|\s*†)", y)
    if m:
        ys.append(int(m.group(1)))
    ys += roky_narodenia(y)
    fakty = [f for f in p.get("f", []) if isinstance(f, str)]
    for f in fakty:
        if f.lstrip().startswith(("*", "pokrst", "pokřt", "nar.")):
            ys += roky_narodenia("* " + f.lstrip().lstrip("*"))
    died = "†" in y or bool(re.match(r"^(?:asi\s*)?" + ROK + POMLCKA + r"(?:asi\s*|pred\s*|po\s*)?" + ROK, y)) \
        or any(f.lstrip().startswith("†") for f in fakty)
    # „† ?“ – zomrel, rok úmrtia neznámy: pri mladom roku narodenia ide do nejasných
    rok_smrti_y = re.search(ROK, y.split("†", 1)[1]) if "†" in y else re.match(
        r"^(?:asi\s*)?" + ROK + POMLCKA + r"(?:asi\s*|pred\s*|po\s*)?" + ROK, y)
    rok_smrti_f = any(re.search(ROK, f) for f in fakty if f.lstrip().startswith("†"))
    smrt_bez_roku = died and not rok_smrti_y and not rok_smrti_f
    return ma_znacku(p.get("note")), ys, died, smrt_bez_roku


def osoba_SIDE(s):
    """Bočná osoba: meno + začiatok textu (rok narodenia býva v zátvorke za menom alebo na začiatku textu)."""
    n, t = s.get("n") or "", s.get("t") or ""
    zac = t[:60]
    text = n + " " + zac
    return ma_znacku(t), roky_narodenia(text), zomrel(n) or "†" in zac, rok_bez_znaku(n)


def rozbor(P, SIDE, cfg, rok=None):
    """Výsledok pre kontrolu: dict so zoznamami (popis, dôvod)."""
    rok = rok or datetime.date.today().year
    rezim, chyba = nastavenie(cfg)
    res = dict(rezim=rezim, chyba=chyba, chranene=[], deti=[], nejasne=[], deti_bez_roku=[], znacka_klame=[],
               web=set())   # web: ("P", číslo) / ("S", poradie v SIDE) – na webe len meno a rok
    rok_P = {}
    polozky = []
    for k, p in sorted(P.items(), key=lambda x: str(x[0])):
        if not isinstance(p, dict):
            continue
        z, ys, died, bez = osoba_P(k, p)
        if ys:
            rok_P[k] = max(ys)
        # len meno a rok: žiadne fakty ani poznámka okrem značky „Žijúci…“
        len_zaklad = not p.get("f") and not p.get("souhrn") and (not p.get("note") or ma_znacku(p.get("note")))
        polozky.append((f"{k} {p.get('n', '')}", z, ys, died, bez, p.get("note"), None, len_zaklad, ("P", k)))
    for i, s in enumerate(SIDE):
        if not isinstance(s, dict):
            continue
        z, ys, died, bez = osoba_SIDE(s)
        t = (s.get("t") or "").strip()
        len_zaklad = bool(re.fullmatch(r"[^()*†]*\(\s*\*\s*(?:asi\s*)?" + ROK + r"\s*\)\s*", s.get("n") or ""))             and (not t or (ma_znacku(t) and len(t) <= 40))
        polozky.append((f"pri {s.get('k')}: {s.get('n', '')}", z, ys, died, bez, s.get("t"), s.get("k"), len_zaklad, ("S", i)))
    for popis, z, ys, died, bez, note, k_pri, len_zaklad, ident in polozky:
        ys_ok = [y for y in ys if y <= rok]
        mlady = [y for y in ys_ok if rok - y < LIVING_YEARS]
        if not died and any(rok - y < CHILD_YEARS for y in ys_ok):
            res["deti"].append((popis, f"nar. {max(ys_ok)}, bez úmrtia", len_zaklad))
            res["web"].add(ident)
        vynimka = _text(note).strip().lower().startswith(VYNIMKA)
        if z:
            dovod = "značka „Žijúci…“"
        elif not died and mlady and rezim == "plna" and not vynimka:
            dovod = f"nar. {max(mlady)}, bez úmrtia"
        else:
            dovod = None
        if dovod and rezim in ("plna", "vyberova"):
            res["chranene"].append((popis, dovod))
            res["web"].add(ident)
        if z and rezim == "vypnuta" and re.search(r"základn|jen základní|len základn", _text(note), re.I):
            res["znacka_klame"].append((popis, "poznámka sľubuje „len základné údaje“, ale ochrana je vypnutá"))
        if k_pri is None and bez and mlady and not z:
            res["nejasne"].append((popis, f"nar. {max(mlady)}, „†“ bez roku – nevieme, kedy zomrel"))
        if k_pri is not None and bez and not z:
            res["nejasne"].append((popis, "rok v zátvorke bez * a † – nevieme, či je to narodenie"))
        if k_pri is not None and not ys and not died and not z:
            if bez:
                pass
            elif rezim == "plna":
                res["nejasne"].append((popis, "bez roku narodenia"))
            # len výpis: vynechá bočné osoby, pri ktorých text spomína iba roky pred DIETA_BEZ_ROKU_OD (starí predkovia
            # partnera zapísaní pri osobe 1 a pod.)
            roky_v_texte = [int(y) for y in re.findall(r"(?<!\d)" + ROK + r"(?!\d)", _text(note))]
            if rok_P.get(k_pri, 0) > DIETA_BEZ_ROKU_OD and not (roky_v_texte and max(roky_v_texte) < DIETA_BEZ_ROKU_OD):
                res["deti_bez_roku"].append((popis, f"bez roku pri osobe nar. {rok_P[k_pri]} – doplň rok, môže ísť o dieťa"))
    return res


def riadky(res, podrobne=False):
    """(chyby, upozornenia, informácie) pre kontrola.py."""
    err, warn, info = [], [], []
    if res["chyba"]:
        err.append(res["chyba"])
        return err, warn, info
    for popis, d, zaklad in res["deti"]:
        info.append(f"ŽIJÚCI – dieťa do {CHILD_YEARS} rokov: {popis} ({d}) – na webe len meno a rok (v každom režime)")
    for popis, d in res["znacka_klame"]:
        warn.append(f"ŽIJÚCI – {popis}: {d}")
    r = res["rezim"]
    sh = (f"ŽIJÚCI: ochrana {r} (web.json „ochrana_zijucich“{'' if r != 'vypnuta' else ', chýba = vypnutá'}); "
          f"chránených {len(res['chranene'])}, detí do {CHILD_YEARS} r. {len(res['deti'])}, nejasných {len(res['nejasne'])}, "
          f"bočných bez roku pri osobách nar. po {DIETA_BEZ_ROKU_OD} {len(res['deti_bez_roku'])}"
          + ("" if podrobne else " – zoznam: kontrola.py --zijuci"))
    info.append(sh)
    if podrobne:
        for popis, kde in res.get("vyskyty", []):
            info.append(f"  meno chránenej osoby vo voľnom texte (ochrana ho neprepisuje): {popis} – {kde}")
        for nadpis, kluc in (("chránený", "chranene"), ("nejasné", "nejasne"), ("bez roku – môže byť dieťa", "deti_bez_roku")):
            for popis, d in res[kluc]:
                info.append(f"  {nadpis}: {popis} – {d}")
    return err, warn, info


def _zakladne_meno(n):
    """Meno bez zátvoriek s dátumami a bez prívlastkov za čiarkou/pomlčkou: „Ján Novák (* 3. 5. 1985 Nitra)“ → „Ján Novák“."""
    n = re.sub(r"\s*\(.*$", "", n or "")
    return re.split(r"\s+[–—-]\s+|,\s*", n)[0].strip()


def _rok(text_ys):
    return max(text_ys) if text_ys else None


def ocisti_web(P, SIDE, docs, recs, hypotezy, cfg, same=None, rezim=None, rok=None):
    """Krok 2: kópie dát pre web, v ktorých chránené osoby majú len meno a rok narodenia.

    Vracia (P, SIDE, docs, recs, sprava). Pôvodné objekty nemení. recs = dict kľúč → zápis (export_web.record_rows).
    Zápis sa vyradí, keď ho cituje len chránená osoba; fotka (dokumenty.json), keď sú na nej len chránené osoby.
    rezim = prepísanie nastavenia (export_web.py --ochrana=…)."""
    if rezim is not None:
        cfg = dict(cfg or {}, ochrana_zijucich=rezim)
    res = rozbor(P, SIDE, cfg, rok)
    if res["chyba"]:
        raise ValueError(res["chyba"])
    same = same or {}
    chr_P = {k for t, k in res["web"] if t == "P"}
    chr_P |= {a for a, c in same.items() if c in chr_P}
    chr_S = {i for t, i in res["web"] if t == "S"}
    sprava = dict(rezim=res["rezim"], osoby=[], zapisy=[], fotky=[], vyskyty=[])
    if not chr_P and not chr_S:
        return P, SIDE, docs, recs, sprava
    P2 = {}
    for k, p in P.items():
        if k not in chr_P:
            P2[k] = p
            continue
        _z, ys, _d, _b = osoba_P(k, p)
        r = _rok(ys)
        P2[k] = {x: p[x] for x in ("n", "st", "sex", "cz", "varianty") if x in p}
        P2[k]["y"] = f"* {r}" if r else ""
        P2[k]["f"] = []
        sprava["osoby"].append(f"{k} {p.get('n', '')}")
    S2 = []
    for i, s in enumerate(SIDE):
        if i not in chr_S:
            S2.append(s)
            continue
        _z, ys, _d, _b = osoba_SIDE(s)
        r = _rok(ys)
        meno = _zakladne_meno(s.get("n"))
        s2 = {x: s[x] for x in ("k", "id") if x in s}
        s2.update(n=f"{meno} (* {r})" if r else meno, t="", r=[])
        S2.append(s2)
        sprava["osoby"].append(f"pri {s.get('k')}: {meno}")
    # zápisy: vyradiť tie, ktoré cituje len chránená osoba
    ostatne, chranene = set(), set()
    for k, p in P.items():
        (chranene if k in chr_P else ostatne).update(p.get("r", []) if isinstance(p, dict) else [])
    for i, s in enumerate(SIDE):
        (chranene if i in chr_S else ostatne).update(s.get("r", []) if isinstance(s, dict) else [])
    for h in hypotezy or []:
        if isinstance(h, dict):
            ostatne.update(h.get("zaznamy", []))
    vyradit = (chranene - ostatne) & set(recs)
    recs2 = {k: v for k, v in recs.items() if k not in vyradit}
    sprava["zapisy"] = sorted(vyradit)
    docs2 = []
    for d in docs:
        os_ = d.get("osoby", [])
        if os_ and all(k in chr_P for k in os_):
            sprava["fotky"].append(d.get("img"))
            continue
        if any(k in chr_P for k in os_):   # fotka s chránenou aj inou osobou ostáva – len výpis
            sprava["vyskyty"].append((d.get("img"), "fotka s chránenou aj nechránenou osobou ostáva na webe"))
        docs2.append(d)
    return P2, S2, docs2, recs2, sprava


def vyskyty_mien(root, P, SIDE, web_ids, issues=(), hypotezy=()):
    """Kde sa meno chránenej osoby objavuje vo voľnom texte (len výpis, nič sa neprepisuje)."""
    mena = {}
    for t, x in web_ids:
        n = _zakladne_meno((P.get(x) or {}).get("n") if t == "P" else (SIDE[x] or {}).get("n"))
        if len(n.split()) >= 2:   # samotné krstné meno je príliš všeobecné
            mena[n] = (t, x)
    if not mena:
        return []
    zdroje = {}
    for f in ("research_log.md", "archivni_dotazy.md", "zajimavosti.md", "pribeh.md"):
        cesta = os.path.join(root, "data", f)
        if os.path.exists(cesta):
            zdroje[f"data/{f}"] = open(cesta, encoding="utf-8-sig").read()
    for k, p in P.items():
        if isinstance(p, dict) and ("P", k) not in web_ids:
            zdroje[f"osoba {k}"] = " ".join([_text(p.get("note")), p.get("souhrn") or ""] + [str(x) for x in p.get("f", [])])
    for i, s in enumerate(SIDE):
        if isinstance(s, dict) and ("S", i) not in web_ids:
            zdroje[f"pri {s.get('k')}: {_zakladne_meno(s.get('n'))}"] = s.get("t") or ""
    zdroje["Čo hľadáme (ISSUES)"] = json.dumps(list(issues), ensure_ascii=False)
    zdroje["hypotézy"] = json.dumps(list(hypotezy), ensure_ascii=False)
    out = []
    for n in sorted(mena):
        kde = [f"{z} {c}×" if c > 1 else z for z, t in zdroje.items() if (c := t.count(n))]
        if kde:
            out.append((n, ", ".join(kde)))
    return out


def nacitaj(root):
    ns = {}
    exec(open(os.path.join(root, "data", "osoby.py"), encoding="utf-8-sig").read(), ns)
    cfg = {}
    w = os.path.join(root, "data", "web.json")
    if os.path.exists(w):
        cfg = json.load(open(w, encoding="utf-8-sig"))
    return ns.get("P", {}), ns.get("SIDE", []), cfg


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    if sys.argv[1:2] in (["-h"], ["--help"]):
        sys.exit(__doc__.strip())
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    P, SIDE, cfg = nacitaj(root)
    res = rozbor(P, SIDE, cfg)
    if not res["chyba"]:
        ns = {}
        exec(open(os.path.join(root, "data", "osoby.py"), encoding="utf-8-sig").read(), ns)
        res["vyskyty"] = vyskyty_mien(root, P, SIDE, res["web"], ns.get("ISSUES", []), ns.get("HYPOTEZY", []))
    e, w, i = riadky(res, podrobne=True)
    for x in e:
        print("CHYBA:", x)
    for x in w:
        print("upozornenie:", x)
    for x in i:
        print("informácia:", x)
    sys.exit(1 if e else 0)
