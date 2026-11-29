#!/usr/bin/env python3
"""Přidá nebo nahradí jednu položku v datech projektu – formát souboru zůstane stejný (odsazení 1, české znaky, konce
řádků LF), takže změna v historii je jen ta jedna položka.

Použití (z kořene projektu):
  zapis.py <soubor> <klíč> <vstup.json> [--sloucit | --prepsat]
    soubor     zaznamy | svazky | prepisy | zvyrazneni | mista | dokumenty   (= data/<soubor>.json)
    klíč       zaznamy: „klic“ zápisu; dokumenty: „img“; ostatní: klíč ve slovníku (id svazku, klíč zápisu, obec)
    vstup.json soubor s jedním objektem JSON (napiš ho nástrojem Write do pracovni/), „-“ = ze vstupu
    --sloucit  jen změní / doplní uvedená pole, ostatní pole položky nechá
    --prepsat  nahradí položku celou, i když nový vstup některá dosavadní pole nemá (ta se ztratí)
Položka se stejným klíčem se nahradí, jinak se přidá na konec. Chyběla-li by v náhradě pole, která položka měla,
nástroj nic nezmění a vypíše je (pak --sloucit, nebo --prepsat). Python skripty ani `sed -i` na data nepoužívej.

  zapis.py odkaz <osoba> <klíč zápisu> [<klíč> …]
    Přidá klíč(e) do seznamu `r` v data/osoby.py: osoba = Kekulého číslo (P), nebo část jména bočního příbuzného
    (SIDE, musí sedět na jediného). Zbytek souboru zůstane doslova, klíč musí být v zaznamy.json.

  zapis.py ged <číslo osoby> <@I…@> [<uid>]
    Vazba osoby na původní strom (GEDCOM z MyHeritage…): nastaví v data/osoby.py pole ged (a uid = _UID).
    Hromadně pro celý strom: ged_import.py <strom.ged> "Výchozí osoba" --ged-id --zapsat.

Doplňky ck-pedigree:
  zapis.py <soubor> --davka <vstup.json> [--sloucit | --prepsat]
    Víc položek naráz: u seznamů (zaznamy, dokumenty, farnosti) seznam objektů [ {…}, {…} ], u slovníků
    (svazky, prepisy, zvyrazneni, mista) objekt { "klíč": {…}, … }. Když je chybná jediná položka, nezapíše nic.
  zapis.py farnosti <obec> <vstup.json>
    data/farnosti.json (seznam): položka se pozná podle obce a období (pole „obec“ a „obdobie“ ve vstupu) – stejná
    obec s jiným obdobím je nová položka.
  zapis.py smaz <soubor> <klíč> [--i-s-odkazy]
    Smaže jednu položku (zbytek souboru zůstane doslova). Odmítne, když na ni ještě něco odkazuje: zápis citovaný
    v osoby.py (r, HYPOTEZY), svazek použitý v zaznamy.json; --i-s-odkazy smaže i tak. U farností klíč „obec|období“.
  zapis.py smaz zapis <klíč zápisu> [--i-s-odkazy]
    Omylem založený zápis: smaže ho naráz ze zaznamy, prepisy a zvyrazneni (výřezy vyrezy/ a zdroje/ smaž ručně).
  zapis.py dennik-oprava <číslo řádku deníku> <starý text> <nový text>
    Oprava v jednom řádku data/research_log.md (řádek „| <číslo> | …“): starý text musí být v řádku právě jednou,
    nový nesmí obsahovat „|“ (rozbil by tabulku). Zbytek souboru zůstane doslova.
"""
import ast, json, os, re, sys
for _s in (sys.stdout, sys.stderr):   # UTF-8 výstup i na Windows bez -X utf8 (cp1250 neumí třeba „→“)
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stdin, "reconfigure"):   # vstup „-“ (roura, heredoc) je UTF-8; na Windows by se jinak četl v cp1250
    sys.stdin.reconfigure(encoding="utf-8-sig")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEZNAMY = {"zaznamy": "klic", "dokumenty": "img", "farnosti": "obec"}   # soubory se seznamem: pole, podle kterého se položka pozná
SEZNAM_DALSI = {"farnosti": "obdobie"}   # druhé pole klíče (stejná obec v jiném období je jiná položka)
SLOVNIKY = {"svazky", "prepisy", "zvyrazneni", "mista"}
WS = re.compile(r"\s*")


def polozky(text):
    """Položky nejvyšší úrovně: [(klíč nebo None, začátek hodnoty, konec hodnoty)] – pozice v původním textu."""
    dec, i = json.JSONDecoder(), WS.match(text).end()
    otevreni, i, out = text[i], i + 1, []
    while True:
        i = WS.match(text, i).end()
        if text[i] in "]}":
            return out
        klic = None
        if otevreni == "{":
            klic, i = dec.raw_decode(text, i)
            i = WS.match(text, WS.match(text, i).end() + 1).end()   # za dvojtečku
        _, j = dec.raw_decode(text, i)
        out.append((klic, i, j))
        i = WS.match(text, j).end()
        if text[i] == ",":
            i += 1


def jako(text, s, e, v):
    """Hodnota v JSON ve stejném stylu jako text[s:e] (na jednom řádku, nebo odsazená po jedné mezeře)."""
    if "\n" not in text[s:e]:
        return json.dumps(v, ensure_ascii=False)
    odsazeni = text[text.rfind("\n", 0, s) + 1:s]
    odsazeni = odsazeni[:len(odsazeni) - len(odsazeni.lstrip())]
    return json.dumps(v, ensure_ascii=False, indent=1).replace("\n", "\n" + odsazeni)


def bajty_pozice(src):
    """(řádek, sloupec v bajtech UTF-8) z ast → pozice v bajtech celého souboru."""
    starts, n = [0], 0
    for radek in src.split(b"\n"):
        n += len(radek) + 1
        starts.append(n)
    return lambda line, col: starts[line - 1] + col


def nacti_osoby(src):
    ns = {}
    exec(compile(src, "data/osoby.py", "exec"), ns)
    return ns


def odkaz(osoba, klice):
    path = os.path.join(ROOT, "data", "osoby.py")
    src = open(path, "rb").read()
    try:
        strom = ast.parse(src)
        pred = nacti_osoby(src)
    except Exception as e:
        sys.exit(f"data/osoby.py nejde načíst ({e}) – oprav ho nejdřív (git diff ukáže poslední změnu).")
    try:
        zaznamy = {z.get("klic") for z in json.load(open(os.path.join(ROOT, "data", "zaznamy.json"), encoding="utf-8-sig"))}
    except (OSError, ValueError) as e:
        sys.exit(f"data/zaznamy.json nejde přečíst ({e}).")
    chybi = [k for k in klice if k not in zaznamy]
    if chybi:
        sys.exit(f"Zápis {', '.join(chybi)} v data/zaznamy.json není – nejdřív ho zapiš (zapis.py zaznamy …).")

    def hodnota(jmeno):   # P = {…} / SIDE = […] na nejvyšší úrovni
        for uzel in strom.body:
            if isinstance(uzel, ast.Assign) and any(isinstance(t, ast.Name) and t.id == jmeno for t in uzel.targets):
                return uzel.value
        return None

    if re.fullmatch(r"\d+", osoba):
        P, k = hodnota("P"), int(osoba)
        volani = None
        if isinstance(P, ast.Dict):
            volani = next((v for kl, v in zip(P.keys, P.values) if isinstance(kl, ast.Constant) and kl.value == k), None)
        if volani is None:
            sys.exit(f"Osoba {k} v P (data/osoby.py) není.")
        popis, stare = f"osoba {k} ({pred['P'][k].get('n')})", pred["P"][k]
    else:
        side = hodnota("SIDE")
        kandidati = []
        for i, v in enumerate(side.elts if isinstance(side, ast.List) else []):
            n = next((kw.value.value for kw in getattr(v, "keywords", []) if kw.arg == "n" and isinstance(kw.value, ast.Constant)), "")
            if osoba.lower() in str(n).lower():
                kandidati.append((i, v, n))
        if len(kandidati) != 1:
            sys.exit(f"Bočního příbuzného „{osoba}“ " + ("v SIDE není." if not kandidati else
                     "je víc: " + "; ".join(n for _, _, n in kandidati) + " – napiš delší část jména."))
        i, volani, n = kandidati[0]
        popis, stare = f"boční příbuzný {n}", pred["SIDE"][i]
    jako_dict = isinstance(volani, ast.Call) and getattr(volani.func, "id", "") == "dict" and not volani.args
    if not (jako_dict or isinstance(volani, ast.Dict)):
        sys.exit(f"{popis}: čekal jsem dict(…) nebo {{…}} – uprav ručně.")

    nove = [k for k in klice if k not in (stare.get("r") or [])]
    if not nove:
        print(f"{popis}: zápis už má, nic neměním.")
        return
    pos = bajty_pozice(src)
    if jako_dict:
        r = next((kw.value for kw in volani.keywords if kw.arg == "r"), None)
    else:
        r = next((v for kl, v in zip(volani.keys, volani.values) if isinstance(kl, ast.Constant) and kl.value == "r"), None)
    # styl uvozovek podle souboru: první řetězec v položce (v ukázce a z importu bývají apostrofy)
    prvni = next((n for n in ast.walk(volani) if isinstance(n, ast.Constant) and isinstance(n.value, str)), None)
    apostrof = prvni is not None and src[pos(prvni.lineno, prvni.col_offset):][:1] == b"'"
    retez = lambda k: (repr(k) if apostrof else json.dumps(k, ensure_ascii=False))
    vlozit = ", ".join(retez(k) for k in nove).encode("utf-8")
    if r is not None:
        if not isinstance(r, ast.List):
            sys.exit(f"{popis}: r není seznam [ … ] – uprav ručně.")
        konec = pos(r.end_lineno, r.end_col_offset) - 1          # pozice „]“
        pred_z = src[:konec].rstrip()
        oddel = b"" if not r.elts else (b" " if pred_z.endswith(b",") else b", ")
    else:
        konec = pos(volani.end_lineno, volani.end_col_offset) - 1   # pozice „)“ nebo „}“
        pred_z = src[:konec].rstrip()
        klic_r = b"r=[" if jako_dict else (retez("r") + ": [").encode()
        oddel = (b" " if pred_z.endswith(b",") else b", ") + klic_r
        vlozit += b"]"
    if r is not None and not r.elts:   # r=[] → r=["klíč"]
        novy = src[:konec] + vlozit + src[konec:]
    else:   # za poslední prvek / argument; mezery a konec řádku před „]“ či „)“ zůstanou
        novy = pred_z + oddel + vlozit + src[len(pred_z):]

    # pojistka: soubor jde načíst, u osoby přibyly jen ty klíče a nic jiného se nezměnilo
    try:
        po = nacti_osoby(novy)
    except Exception as e:
        sys.exit(f"Úprava by rozbila data/osoby.py ({e}) – nic jsem nezapsal, uprav ručně.")
    ocekavane = dict(pred)
    if popis.startswith("osoba"):
        ocekavane["P"] = {**pred["P"], k: {**stare, "r": (stare.get("r") or []) + nove}}
    else:
        ocekavane["SIDE"] = [*pred["SIDE"][:i], {**stare, "r": (stare.get("r") or []) + nove}, *pred["SIDE"][i + 1:]]
    for jmeno in ("P", "SIDE", "LINES", "ISSUES", "HYPOTEZY", "SAME"):
        if po.get(jmeno) != ocekavane.get(jmeno):
            sys.exit(f"Úprava by změnila i {jmeno} – nic jsem nezapsal, uprav ručně.")

    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(novy)
    os.replace(tmp, path)
    print(f"data/osoby.py: {popis} – přidán zápis {', '.join(nove)}")


def nastav(k, pole):
    """Nastaví u osoby k v P (data/osoby.py) textová pole (např. ged, uid): existující hodnotu nahradí, chybějící
    pole přidá na konec dict(…). Zbytek souboru zůstane doslova; pojistka jako u odkaz()."""
    path = os.path.join(ROOT, "data", "osoby.py")
    src = open(path, "rb").read()
    try:
        pred = nacti_osoby(src)
    except Exception as e:
        sys.exit(f"data/osoby.py nejde načíst ({e}) – oprav ho nejdřív (git diff ukáže poslední změnu).")
    if k not in pred.get("P", {}):
        sys.exit(f"Osoba {k} v P (data/osoby.py) není.")
    stare = pred["P"][k]
    zmeny = {kl: v for kl, v in pole.items() if stare.get(kl) != v}
    if not zmeny:
        print(f"data/osoby.py: osoba {k} ({stare.get('n')}) – už má {', '.join(f'{a}={b}' for a, b in pole.items())}")
        return
    novy = src
    for kl, v in zmeny.items():
        strom = ast.parse(novy)
        P = next((u.value for u in strom.body if isinstance(u, ast.Assign)
                  and any(isinstance(t, ast.Name) and t.id == "P" for t in u.targets)), None)
        volani = next((v2 for kk, v2 in zip(P.keys, P.values) if isinstance(kk, ast.Constant) and kk.value == k), None) \
            if isinstance(P, ast.Dict) else None
        jako_dict = isinstance(volani, ast.Call) and getattr(volani.func, "id", "") == "dict" and not volani.args
        if not (jako_dict or isinstance(volani, ast.Dict)):
            sys.exit(f"osoba {k}: čekal jsem dict(…) nebo {{…}} – uprav ručně.")
        pos = bajty_pozice(novy)
        prvni = next((n for n in ast.walk(volani) if isinstance(n, ast.Constant) and isinstance(n.value, str)), None)
        apostrof = prvni is not None and novy[pos(prvni.lineno, prvni.col_offset):][:1] == b"'"
        retez = lambda s: (repr(s) if apostrof else json.dumps(s, ensure_ascii=False)).encode("utf-8")
        if jako_dict:
            uzel = next((kw.value for kw in volani.keywords if kw.arg == kl), None)
        else:
            uzel = next((v2 for kk, v2 in zip(volani.keys, volani.values)
                         if isinstance(kk, ast.Constant) and kk.value == kl), None)
        if uzel is not None:   # nahradit hodnotu
            a, b = pos(uzel.lineno, uzel.col_offset), pos(uzel.end_lineno, uzel.end_col_offset)
            novy = novy[:a] + retez(v) + novy[b:]
        else:                  # přidat za poslední argument / položku
            konec = pos(volani.end_lineno, volani.end_col_offset) - 1   # „)“ nebo „}“
            pred_z = novy[:konec].rstrip()
            oddel = b" " if pred_z.endswith(b",") else b", "
            klic = (kl + "=").encode() if jako_dict else retez(kl) + b": "
            novy = pred_z + oddel + klic + retez(v) + novy[len(pred_z):]
    try:
        po = nacti_osoby(novy)
    except Exception as e:
        sys.exit(f"Úprava by rozbila data/osoby.py ({e}) – nic jsem nezapsal, uprav ručně.")
    ocekavane = dict(pred)
    ocekavane["P"] = {**pred["P"], k: {**stare, **zmeny}}
    for jmeno in ("P", "SIDE", "LINES", "ISSUES", "HYPOTEZY", "SAME"):
        if po.get(jmeno) != ocekavane.get(jmeno):
            sys.exit(f"Úprava by změnila i {jmeno} – nic jsem nezapsal, uprav ručně.")
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(novy)
    os.replace(tmp, path)
    print(f"data/osoby.py: osoba {k} ({stare.get('n')}) – " + ", ".join(f"{a}={b}" for a, b in zmeny.items()))


def zacatky(text):
    """Začátky položek nejvyšší úrovně (u slovníku začátek klíče) – pro mazání bez přeformátování souboru."""
    dec, i = json.JSONDecoder(), WS.match(text).end()
    otevreni, i, out = text[i], i + 1, []
    while True:
        i = WS.match(text, i).end()
        if text[i] in "]}":
            return out
        out.append(i)
        if otevreni == "{":
            _, i = dec.raw_decode(text, i)
            i = WS.match(text, WS.match(text, i).end() + 1).end()
        _, j = dec.raw_decode(text, i)
        i = WS.match(text, j).end()
        if text[i] == ",":
            i += 1


def nacti(nazev):
    path = os.path.join(ROOT, "data", nazev + ".json")
    seznam = nazev in SEZNAMY
    text = open(path, encoding="utf-8-sig").read() if os.path.exists(path) else ""
    try:
        data = json.loads(text) if text.strip() else ([] if seznam else {})
        if not isinstance(data, list if seznam else dict):
            raise ValueError("čekal jsem " + ("seznam [ … ]" if seznam else "slovník { … }"))
    except ValueError as e:
        raise ValueError(f"data/{nazev}.json nejde přečíst ({e}) – oprav ho nejdřív (git diff ukáže poslední změnu).")
    return path, text


def uloz(path, text):
    json.loads(text)   # pojistka: výsledek musí být platný JSON
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, path)   # celý soubor naráz – při chybě nezůstane rozepsaný


def najdi(nazev, data, poz, klic, obj=None):
    """Pořadí položky s klíčem (u farností obec + období ze vstupu nebo z klíče „obec|období“), jinak None."""
    if nazev in SEZNAMY:
        pole, dalsi = SEZNAMY[nazev], SEZNAM_DALSI.get(nazev)
        hodnota2 = None
        if dalsi:
            if obj is not None:
                hodnota2 = obj.get(dalsi)
            elif "|" in klic:
                klic, hodnota2 = klic.split("|", 1)
        for n, x in enumerate(data):
            if isinstance(x, dict) and x.get(pole) == klic and (not dalsi or hodnota2 is None or x.get(dalsi) == hodnota2):
                return n
        return None
    return next((n for n, (k, _, _) in enumerate(poz) if k == klic), None)


def zapis_text(nazev, text, klic, obj, sloucit, prepsat):
    """Nový text souboru s jednou přidanou / nahrazenou položkou → (text, „přidáno“ | „změněno“). Chyba = ValueError."""
    if not isinstance(obj, dict):
        raise ValueError("Vstup musí být jeden objekt JSON ({…}).")
    seznam = nazev in SEZNAMY
    if seznam and obj.setdefault(SEZNAMY[nazev], klic) != klic:
        raise ValueError(f"Klíč „{klic}“ nesedí s „{SEZNAMY[nazev]}“ ve vstupu („{obj[SEZNAMY[nazev]]}“).")
    data = json.loads(text) if text.strip() else ([] if seznam else {})
    poz = polozky(text) if data else []
    idx = najdi(nazev, data, poz, klic, obj)
    stare = None if idx is None else (data[idx] if seznam else data[klic])
    nove = {**stare, **obj} if sloucit and isinstance(stare, dict) else obj
    ztracena = sorted(set(stare) - set(nove)) if isinstance(stare, dict) and not prepsat else []
    if ztracena:   # tiché přepsání by smazalo pole (např. podrobný seznam obcí svazku)
        raise ValueError(f"data/{nazev}.json: „{klic}“ už existuje a náhrada nemá pole {', '.join(ztracena)} – nic jsem "
                         "nezměnil. Doplnit / změnit jen uvedená pole: --sloucit; nahradit celé (pole se ztratí): --prepsat.")
    if not poz:   # prázdný nebo nový soubor
        text = json.dumps([nove] if seznam else {klic: nove}, ensure_ascii=False, indent=1) + "\n"
    elif idx is not None:   # nahradit jen text té jedné položky, zbytek souboru zůstane doslova
        _, s, e = poz[idx]
        text = text[:s] + jako(text, s, e, nove) + text[e:]
    else:   # přidat za poslední položku ve stejném stylu
        _, s, e = poz[-1]
        radek = text[text.rfind("\n", 0, s) + 1:s]
        odsazeni = radek[:len(radek) - len(radek.lstrip())]
        text = (text[:e] + ",\n" + odsazeni + ("" if seznam else json.dumps(klic, ensure_ascii=False) + ": ")
                + jako(text, s, e, nove) + text[e:])
    json.loads(text)
    return text, ("přidáno" if idx is None else "změněno")


def smaz_text(nazev, text, klic):
    """Text souboru bez jedné položky; None, když tam není."""
    data = json.loads(text) if text.strip() else []
    if not data:
        return None
    poz, zac = polozky(text), zacatky(text)
    idx = najdi(nazev, data, poz, klic)
    if idx is None:
        return None
    if len(poz) == 1:   # jediná položka → prázdný seznam / slovník
        return text[:zac[0]].rstrip() + text[poz[0][2]:].lstrip()
    if idx < len(poz) - 1:   # od začátku položky po začátek další (s čárkou a odsazením)
        return text[:zac[idx]] + text[zac[idx + 1]:]
    return text[:poz[idx - 1][2]] + text[poz[idx][2]:]   # poslední: od konce předchozí (i s čárkou)


def odkazy_na(nazev, klic):
    """Kdo ještě odkazuje na položku (aby smazání nerozbilo data)."""
    out = []
    if nazev in ("zaznamy", "prepisy", "zvyrazneni"):
        src = open(os.path.join(ROOT, "data", "osoby.py"), encoding="utf-8-sig").read() \
            if os.path.exists(os.path.join(ROOT, "data", "osoby.py")) else ""
        if src:
            ns = nacti_osoby(src)
            for k, p in ns.get("P", {}).items():
                if klic in p.get("r", []):
                    out.append(f"osoba {k}")
            for s in ns.get("SIDE", []):
                if klic in s.get("r", []):
                    out.append(f"boční příbuzný {s.get('n', '?')}")
            for h in ns.get("HYPOTEZY", []):
                if isinstance(h, dict) and klic in h.get("zaznamy", []):
                    out.append(f"hypotéza {h.get('nadpis', '?')}")
    if nazev == "svazky":
        zp = os.path.join(ROOT, "data", "zaznamy.json")
        if os.path.exists(zp):
            out += [f"zápis {z.get('klic')}" for z in json.load(open(zp, encoding="utf-8-sig")) if z.get("svazek") == klic]
    return out


def smaz(nazev, klic, i_s_odkazy):
    soubory = ["zaznamy", "prepisy", "zvyrazneni"] if nazev == "zapis" else [nazev]
    if not set(soubory) <= {*SEZNAMY, *SLOVNIKY}:
        sys.exit(__doc__)
    odk = [] if i_s_odkazy else odkazy_na(soubory[0], klic)
    if odk:
        sys.exit(f"„{klic}“ ještě používá: {', '.join(odk[:8])}{' …' if len(odk) > 8 else ''} – nic jsem nesmazal. "
                 "Nejdřív odkazy oprav (nebo --i-s-odkazy, když je to záměr).")
    hotovo = []
    for nz in soubory:
        try:
            path, text = nacti(nz)
        except ValueError as e:
            sys.exit(str(e))
        novy = smaz_text(nz, text, klic)
        if novy is not None:
            uloz(path, novy)
            hotovo.append(nz)
    if not hotovo:
        sys.exit(f"„{klic}“ jsem v data/{', data/'.join(s + '.json' for s in soubory)} nenašel – nic jsem nesmazal.")
    print(f"smazáno „{klic}“ z: {', '.join('data/' + s + '.json' for s in hotovo)}")
    if nazev == "zapis":
        obrazky = [d + "/" + klic + ".jpg" for d in ("vyrezy", "zdroje") if os.path.exists(os.path.join(ROOT, d, klic + ".jpg"))]
        if obrazky:
            print("obrázky zůstaly (smaž je ručně, jsou-li zbytečné):", ", ".join(obrazky))


def dennik_oprava(cislo, stary, novy):
    path = os.path.join(ROOT, "data", "research_log.md")
    if "|" in novy.replace("\\|", ""):
        sys.exit("Nový text obsahuje „|“ – rozbil by tabulku deníku (piš „/“ nebo „\\|“). Nic jsem nezměnil.")
    radky = open(path, encoding="utf-8").read().split("\n")
    kde = [n for n, r in enumerate(radky) if re.match(r"^\|\s*" + re.escape(cislo) + r"\s*\|", r)]
    if len(kde) != 1:
        sys.exit(f"Řádek deníku „| {cislo} |“ jsem našel {len(kde)}× – nic jsem nezměnil.")
    r = radky[kde[0]]
    if r.count(stary) != 1:
        sys.exit(f"Starý text je v řádku {cislo} {r.count(stary)}× (musí právě jednou) – nic jsem nezměnil.")
    radky[kde[0]] = r.replace(stary, novy)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(radky))
    os.replace(tmp, path)
    print(f"data/research_log.md: řádek {cislo} opraven")


def main():
    if sys.argv[1:2] == ["ged"]:
        if len(sys.argv) not in (4, 5) or not re.fullmatch(r"\d+", sys.argv[2]) \
                or not re.fullmatch(r"@[^@\s]+@", sys.argv[3]):
            sys.exit("Použití: zapis.py ged <číslo osoby> <@I…@> [<uid>]  (ID osoby z původního GEDCOM, např. @I500001@)")
        return nastav(int(sys.argv[2]), {"ged": sys.argv[3], **({"uid": sys.argv[4]} if len(sys.argv) == 5 else {})})
    if sys.argv[1:2] == ["odkaz"]:
        if len(sys.argv) < 4:
            sys.exit(__doc__)
        return odkaz(sys.argv[2], sys.argv[3:])
    if sys.argv[1:2] == ["smaz"]:
        args = [a for a in sys.argv[2:] if a != "--i-s-odkazy"]
        if len(args) != 2:
            sys.exit(__doc__)
        return smaz(args[0], args[1], "--i-s-odkazy" in sys.argv)
    if sys.argv[1:2] == ["dennik-oprava"]:
        if len(sys.argv) != 5:
            sys.exit(__doc__)
        return dennik_oprava(sys.argv[2], sys.argv[3], sys.argv[4])
    args = [a for a in sys.argv[1:] if a not in ("--sloucit", "--prepsat")]
    sloucit, prepsat = "--sloucit" in sys.argv, "--prepsat" in sys.argv
    if sloucit and prepsat:
        sys.exit("--sloucit a --prepsat nejdou spolu – vyber jedno.")
    davka = len(args) == 3 and args[1] == "--davka"
    if len(args) != 3 or args[0] not in {*SEZNAMY, *SLOVNIKY}:
        sys.exit(__doc__)
    nazev, klic, vstup = args[0], (None if davka else args[1]), args[2]
    try:
        obj = json.load(sys.stdin if vstup == "-" else open(vstup, encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        sys.exit(f"Vstup {vstup} není platný JSON: {e}")
    try:
        path, text = nacti(nazev)
        if not davka:
            text, akce = zapis_text(nazev, text, klic, obj, sloucit, prepsat)
            hlasky = [f"data/{nazev}.json: {akce} „{klic}“"]
        else:   # celá dávka v paměti; zapíše se, jen když projdou všechny položky
            if nazev in SEZNAMY:
                if not isinstance(obj, list):
                    raise ValueError(f"Dávka pro {nazev} musí být seznam objektů [ {{…}}, … ].")
                polozky_davky = [(o.get(SEZNAMY[nazev]) if isinstance(o, dict) else None, o) for o in obj]
            else:
                if not isinstance(obj, dict):
                    raise ValueError(f"Dávka pro {nazev} musí být objekt {{ \"klíč\": {{…}}, … }}.")
                polozky_davky = list(obj.items())
            hlasky = []
            for n, (k, o) in enumerate(polozky_davky, 1):
                if not k:
                    raise ValueError(f"Položka {n} dávky nemá klíč („{SEZNAMY.get(nazev, 'klíč')}“).")
                try:
                    text, akce = zapis_text(nazev, text, k, o, sloucit, prepsat)
                except ValueError as e:
                    raise ValueError(f"Položka {n} („{k}“): {e} Nic jsem nezapsal.")
                hlasky.append(f"data/{nazev}.json: {akce} „{k}“")
    except ValueError as e:
        sys.exit(str(e))
    uloz(path, text)
    print("\n".join(hlasky))


if __name__ == "__main__":
    main()
