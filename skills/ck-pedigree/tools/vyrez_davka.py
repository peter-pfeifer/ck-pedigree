#!/usr/bin/env python3
"""Výrezy a rámčeky pre viac zápisov naraz + jedna kontrolná montáž (ck-pedigree).

Použitie (z koreňa projektu):  python3 -I tools/vyrez_davka.py pracovni/vyrezy.json [--skusobne] [--prepis]
Vstup = zoznam položiek (JSON), napr.:
  [{"klic": "holice_krest_jan_novak_1850", "snimek": "pracovni/aron_1234_56.jpg", "oblast": [0.1, 0.4, 0.95, 0.6],
    "ramceky": [[0.0, 0.2, 1.0, 0.9]], "pozn": "krst Jána, celý zápis s okrajom"},
   {"klic": "holice_snatek_1875", "casti": [{"snimek": "pracovni/a_206.jpg", "oblast": [0.5, 0.8, 1, 0.95]},
                                            {"snimek": "pracovni/a_207.jpg", "oblast": [0, 0.1, 0.5, 0.4]}]}]
  klic     kľúč zápisu (výstup vyrezy/<klic>.jpg a zdroje/<klic>.jpg)
  snimek   snímka celej strany; oblast = zlomky 0–1 strany (bez nej celá strana); kontrast: true = vybledlý zápis
  casti    zápis cez dve (a viac) snímok: časti sa poskladajú pod seba (potrebuje Pillow – nástroj si ho doinštaluje
           ako vyrez.py, tools/obrazky.py); bez ramceky dostane každá časť svoj rámček
  ramceky  rámčeky v zlomkoch VÝREZU (ako ramecek.py); bez nich jeden rámček cez celý výrez
  pozn     poznámka k rámčeku (bez nej ostane doterajšia)
  prepis   true = výrez s týmto kľúčom už je a má sa nahradiť; bez toho je existujúci výrez chybou zoznamu
Najprv overí celý zoznam (súbory, zlomky, kľúče) – pri chybe nič neurobí. Potom pre každú položku vyrez.py
a ramecek.py (ImageMagick, alebo Pillow) a nakoniec montáž všetkých náhľadov s rámčekmi: pracovni/vyrezy_montaz.jpg,
pri viac ako 12 výrezoch (alebo veľmi vysokých) vyrezy_montaz_1.jpg, _2.jpg… Staré montáže pritom zmaže (pomocník môže pripraviť zoznam, hlavný model skontroluje montáž).
  --skusobne   len overí zoznam a vypíše, čo by urobil
  --prepis     nahradí existujúce výrezy pri všetkých položkách (ako „prepis“: true pri každej)
"""
import glob
import json
import os
import re
import subprocess
import sys

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)   # -I nepridá priečinok nástroja
import obrazky  # noqa: E402

PY = [sys.executable, "-I", "-X", "utf8"]
MONTAZ = os.path.join(ROOT, "pracovni", "vyrezy_montaz.jpg")
NA_MONTAZ, VYSKA = 12, 8000   # najviac výrezov a pixelov výšky na jeden obrázok montáže


def tvar(n, jeden, dva_styri, pat):
    """Slovenský tvar podľa počtu: 1 položka, 2–4 položky, 5 (a 0) položiek."""
    return jeden if n == 1 else dva_styri if 2 <= n <= 4 else pat


def zlomky(o, kde):
    if not (isinstance(o, (list, tuple)) and len(o) == 4 and all(isinstance(x, (int, float)) for x in o)
            and 0 <= o[0] < o[2] <= 1 and 0 <= o[1] < o[3] <= 1):
        raise ValueError(f"{kde}: oblasť musí byť [x0, y0, x1, y1] v zlomkoch 0–1 (x0 < x1, y0 < y1), nie {o}")


def existuje(klic):
    return [f"{d}/{klic}.jpg" for d in ("zdroje", "vyrezy") if os.path.exists(os.path.join(ROOT, d, klic + ".jpg"))]


def over(polozky, prepis=False):
    """Overí celý zoznam; vráti zoznam chýb (prázdny = v poriadku)."""
    chyby, videne = [], set()
    if not isinstance(polozky, list) or not polozky:
        return ["vstup musí byť neprázdny zoznam položiek [ {…}, … ]"]
    zp = os.path.join(ROOT, "data", "zaznamy.json")
    zname = {z.get("klic") for z in json.load(open(zp, encoding="utf-8-sig"))} if os.path.exists(zp) else None
    for n, p in enumerate(polozky, 1):
        kde = f"položka {n}"
        try:
            if not isinstance(p, dict) or not p.get("klic"):
                raise ValueError(f"{kde}: chýba „klic“")
            kde = f"položka {n} ({p['klic']})"
            if not (isinstance(p["klic"], str) and re.fullmatch(r"[A-Za-z0-9_-]+", p["klic"])):
                raise ValueError(f"{kde}: „klic“ musí byť text – písmená bez diakritiky, číslice, _ a -")
            for pole in ("kontrast", "prepis"):
                if not isinstance(p.get(pole, False), bool):
                    raise ValueError(f"{kde}: „{pole}“ musí byť true alebo false bez úvodzoviek, nie {p[pole]!r}")
            for pole in ("casti", "ramceky"):
                if not isinstance(p.get(pole) or [], list):
                    raise ValueError(f"{kde}: „{pole}“ musí byť zoznam [ … ]")
            if not isinstance(p.get("pozn") or "", str):
                raise ValueError(f"{kde}: „pozn“ musí byť text")
            if p["klic"] in videne:
                raise ValueError(f"{kde}: kľúč je v zozname dvakrát")
            videne.add(p["klic"])
            casti = p.get("casti") or [{"snimek": p.get("snimek"), "oblast": p.get("oblast")}]
            for c in casti:
                if not isinstance(c, dict) or not isinstance(c.get("snimek") or "", str):
                    raise ValueError(f"{kde}: každá časť musí byť {{\"snimek\": \"pracovni/…jpg\", \"oblast\": […]}}, nie {c!r}")
                if not c.get("snimek") or not os.path.isfile(os.path.join(ROOT, c["snimek"])):
                    raise ValueError(f"{kde}: snímka „{c.get('snimek')}“ neexistuje")
                if c.get("oblast") is not None:
                    zlomky(c["oblast"], kde)
            for b in p.get("ramceky") or []:
                zlomky(b, kde + ", rámček")
            if existuje(p["klic"]) and not (prepis or p.get("prepis") is True):
                raise ValueError(f"{kde}: výrez už existuje ({', '.join(existuje(p['klic']))}) – ak patrí inému zápisu, "
                                 "daj iný kľúč; ak sa má nahradiť, pridaj „prepis“: true (všetky naraz --prepis)")
            if zname is not None and p["klic"] not in zname:
                print(f"  pozn.: {kde}: kľúč ešte nie je v data/zaznamy.json (výrez urobím, zápis doplň)")
        except ValueError as e:
            chyby.append(str(e))
    return chyby


def poskladaj(p):
    """Výrez z viacerých snímok pod seba (Pillow) → zdroje/ a vyrezy/; vráti rámčeky po častiach."""
    from PIL import Image
    kusy = []
    for c in p["casti"]:
        im = obrazky.otvor(os.path.join(ROOT, c["snimek"]))
        o = c.get("oblast") or [0, 0, 1, 1]
        w, h = im.size
        kusy.append(im.crop((round(o[0] * w), round(o[1] * h), round(o[2] * w), round(o[3] * h))).convert("RGB"))
    sirka, medzera = max(k.size[0] for k in kusy), 20
    kusy = [k if k.size[0] == sirka else k.resize((sirka, round(k.size[1] * sirka / k.size[0])), Image.LANCZOS) for k in kusy]
    vyska = sum(k.size[1] for k in kusy) + medzera * (len(kusy) - 1)
    spolu = Image.new("RGB", (sirka, vyska), "white")
    y, boxy = 0, []
    for k in kusy:
        spolu.paste(k, (0, y))
        boxy.append([0.0, round(y / vyska, 3), 1.0, round((y + k.size[1]) / vyska, 3)])
        y += k.size[1] + medzera
    if p.get("kontrast"):
        spolu = obrazky.kontrast(spolu)
    for d in ("zdroje", "vyrezy"):
        os.makedirs(os.path.join(ROOT, d), exist_ok=True)
    obrazky.uloz_jpg(spolu, os.path.join(ROOT, "zdroje", p["klic"] + ".jpg"), 90)
    obrazky.uloz_jpg(obrazky.zmensi(spolu, 1800), os.path.join(ROOT, "vyrezy", p["klic"] + ".jpg"), 85)
    return boxy


def montaz(kluce):
    """Náhľady s rámčekmi pod sebou, najviac NA_MONTAZ na obrázok (a najviac VYSKA px, aby sa dali prečítať).
    Jeden obrázok = vyrezy_montaz.jpg, viac = vyrezy_montaz_1.jpg, _2.jpg… Vráti ich zoznam."""
    for f in glob.glob(os.path.join(glob.escape(os.path.dirname(MONTAZ)), "vyrezy_montaz*.jpg")):
        if re.fullmatch(r"vyrezy_montaz(_\d+)?\.jpg", os.path.basename(f)):
            os.remove(f)   # montáž z minulej dávky – inak by sa dala skontrolovať stará
    nahlady = [(k, os.path.join(ROOT, "pracovni", f"ramecek_{k}.jpg")) for k in kluce]
    nahlady = [(k, f) for k, f in nahlady if os.path.exists(f)]
    if not nahlady:
        return []
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        magick = obrazky.najdi_magick()
        if not magick:
            return []
        davky = [nahlady[i:i + NA_MONTAZ] for i in range(0, len(nahlady), NA_MONTAZ)]
        ciele = nazvy(len(davky))
        for d, ciel in zip(davky, ciele):
            subprocess.run([magick, *[f for _, f in d], "-resize", f"900x{VYSKA // 4}", "-background", "white",
                            "-splice", "0x30", "-append", ciel], check=True)
        return ciele
    davky, vyska = [], 0
    for k, f in nahlady:
        with Image.open(f) as im:
            w, h = im.size
        m = min(900 / w, (VYSKA - 38) / h)   # veľmi vysoký výrez zmenšiť, aby sa vošiel na jeden obrázok
        w, h = max(1, round(w * m)), max(1, round(h * m))
        if not davky or len(davky[-1]) == NA_MONTAZ or vyska + h + 38 > VYSKA:
            davky.append([])
            vyska = 0
        davky[-1].append((k, f, w, h))
        vyska += h + 38
    ciele = nazvy(len(davky))
    for d, ciel in zip(davky, ciele):
        spolu = Image.new("RGB", (900, sum(h + 38 for *_, h in d)), (200, 200, 200))
        y = 0
        for k, f, w, h in d:
            spolu.paste("white", (0, y, 900, y + 28 + h))
            ImageDraw.Draw(spolu).text((6, y + 6), k, fill=(0, 0, 0))
            with Image.open(f) as im:
                spolu.paste(im.convert("RGB").resize((w, h)), (0, y + 28))
            y += h + 38
        spolu.save(ciel, quality=80)
    return ciele


def nazvy(n):
    return [MONTAZ] if n == 1 else [f"{MONTAZ[:-4]}_{i}.jpg" for i in range(1, n + 1)]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    prepis = "--prepis" in sys.argv
    if len(args) != 1:
        sys.exit(__doc__)
    try:
        polozky = json.load(open(args[0], encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        sys.exit(f"Vstup {args[0]} nejde prečítať ako JSON: {e}")
    chyby = over(polozky, prepis)
    if chyby:
        sys.exit("Zoznam má chyby – nič som neurobil:\n  " + "\n  ".join(chyby))
    if "--skusobne" in sys.argv:
        for p in polozky:
            casti = p.get("casti") or [p]
            print(f"  {p['klic']}: " + " + ".join(f"{c['snimek']} {c.get('oblast') or 'celá strana'}" for c in casti)
                  + f", rámčeky {len(p.get('ramceky') or []) or ('po častiach' if p.get('casti') else 'celý výrez')}")
        print(f"Skúšobný beh – {len(polozky)} {tvar(len(polozky), 'položka', 'položky', 'položiek')} v poriadku, nič som neurobil.")
        return 0
    magick = obrazky.nastroj()   # bez ImageMagicku zabezpečí Pillow (prípadne sa spustí znova v .venv-obrazky)
    if magick is not None and any(p.get("casti") for p in polozky):
        obrazky.zabezpec_pillow()   # skladanie častí robí Pillow aj pri ImageMagicku
    hotove = []
    zv = os.path.join(ROOT, "data", "zvyrazneni.json")
    stare = json.load(open(zv, encoding="utf-8-sig")) if os.path.exists(zv) else {}
    for p in polozky:
        nahrada = bool(existuje(p["klic"]))
        if p.get("casti"):
            boxy = poskladaj(p)
            print(f"uložené: zdroje/{p['klic']}.jpg a vyrezy/{p['klic']}.jpg ({len(p['casti'])} {tvar(len(p['casti']), 'časť', 'časti', 'častí')})")
        else:
            prikaz = PY + [os.path.join(TOOLS, "vyrez.py"), os.path.join(ROOT, p["snimek"]), p["klic"]]
            if p.get("oblast"):
                prikaz.append(",".join(str(x) for x in p["oblast"]))
            if p.get("kontrast"):
                prikaz.append("--kontrast")
            if nahrada:   # povolené v over()
                prikaz.append("--prepis")
            r = subprocess.run(prikaz, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
            if r.returncode != 0:
                sys.exit(f"{p['klic']}: vyrez.py zlyhal – {(r.stdout + r.stderr).strip()[-400:]}\n"
                         f"Hotové: {', '.join(hotove) or 'nič'}.")
            # upozornenie na starý rámček sem nepatrí – dávka hneď urobí nový
            print("\n".join(x for x in (r.stdout or "").strip().split("\n") if not x.startswith("POZOR: rámček")))
            boxy = [[0.01, 0.01, 0.99, 0.99]]
        boxy = p.get("ramceky") or boxy
        prikaz = PY + [os.path.join(TOOLS, "ramecek.py"), p["klic"], *[",".join(str(x) for x in b) for b in boxy]]
        stary = stare.get(p["klic"]) or {}
        pozn = p["pozn"] if "pozn" in p else stary.get("note")
        if pozn:
            prikaz += ["--pozn", pozn]
        if stary.get("boxes") and not p.get("ramceky"):
            print(f"  pozn.: {p['klic']}: doterajší rámček patril k starému výrezu, nahradil som ho rámčekom cez celý výrez "
                  "– over montáž, prípadne doplň „ramceky“")
        r = subprocess.run(prikaz, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        if r.returncode != 0:
            sys.exit(f"{p['klic']}: ramecek.py zlyhal – {(r.stdout + r.stderr).strip()[-400:]}\nHotové: {', '.join(hotove) or 'nič'}.")
        hotove.append(p["klic"])
    try:
        m, chyba = montaz(hotove), ""
    except Exception as e:   # výrezy aj rámčeky sú už zapísané – chybná montáž nesmie vyzerať ako chyba dávky
        m, chyba = [], f"{type(e).__name__}: {e}"
    print(f"Hotovo: {len(hotove)} {tvar(len(hotove), 'výrez', 'výrezy', 'výrezov')} s rámčekmi."
          + (f" Skontroluj {'montáž' if len(m) == 1 else 'všetky montáže:'} {', '.join(os.path.relpath(x, ROOT) for x in m)}"
             " (každý náhľad s rámčekom)." if m else ""))
    if not m:
        print(f"POZOR: kontrolná montáž nevznikla{f' ({chyba})' if chyba else ''} – výrezy sú hotové, "
              "pozri si náhľady jednotlivo: pracovni/ramecek_<kľúč>.jpg")
    return 0


if __name__ == "__main__":
    sys.exit(main())
