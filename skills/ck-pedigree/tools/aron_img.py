#!/usr/bin/env python3
"""Stiahnutie snímky matriky z portálu ARON (SOA Zámrsk, aron.vychodoceskearchivy.cz).

Použitie:
  aron_img.py <apu_id> <snimek> [uroven] [vystup.jpg] [x0,y0,x1,y1]
      uroven: 0 = plné rozlíšenie, 1 = polovica (predvolené), 2 = štvrtina
      x0,y0,x1,y1: len výrez (zlomky 0..1 celej stránky)
      Sťahuje celý sken jednou požiadavkou (ako tlačidlo „stáhnout“ v ARONe) a výrez aj zmenšenie robí z disku;
      sken sa uloží do zdieľanej medzipamäte (tools/cache.py), ďalšie výrezy tej istej stránky už na archív nejdú.
      Keď sa sken nedá stiahnuť, vezme dlaždice (pomalšie, desiatky požiadaviek).
      Bez ImageMagicku (ck-pedigree): úroveň 0 bez výrezu uloží sken bez zmeny a nepotrebuje nič; zmenšenie,
      výrez a skladanie dlaždíc urobí knižnica Pillow (tools/obrazky.py – ako vyrez.py, prípadne ju jednorazovo
      nainštaluje do .venv-obrazky). Keď nejde ani jedno, skončí hláškou skôr, než sa na archív čokoľvek pošle.
  aron_img.py <apu_id> info          -> názov zväzku a počet snímok
  aron_img.py <apu_id> link <n>      -> trvalý odkaz na snímku n v prehliadači ARON (pole "odkaz" v zaznamy.json)
  aron_img.py <apu_id> svazek        -> zapíše zväzok do data/svazky.json (kľúč = prvých 8 znakov apu_id)

Popis zväzkov sa ukladá do pracovni/.cache_aron/<apu_id>.json (v priečinku projektu).
"""
import http.client, json, math, os, shutil, ssl, subprocess, sys, tempfile, time, urllib.error, urllib.request
import concurrent.futures as cf
import xml.etree.ElementTree as ET
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import slusne  # noqa: E402 – brzda proti zablokování archivem (společný limit dotazů, tools/slusne.py)
import cache  # noqa: E402 – výřez a zmenšení z uloženého skenu
import obrazky  # noqa: E402 – ImageMagick, nebo Pillow (.venv-obrazky), jako vyrez.py
for _s in (sys.stdout, sys.stderr):   # UTF-8 výstup i na Windows bez -X utf8 (cp1250 neumí třeba „→“)
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

API = "https://aron.vychodoceskearchivy.cz/api/aron"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "pracovni", ".cache_aron")


SOF = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}   # značky rámce JPEG s rozměry


def rozmer_jpeg(data):
    """(šírka, výška) z hlavičky JPEG (značka SOF) bez knižníc; None, keď ju nenájde (nie je to JPEG, je poškodený)."""
    if data[:2] != b"\xff\xd8":
        return None
    i = 2
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            return None
        m = data[i + 1]
        if m == 0xFF:                                   # vyplňovací bajt
            i += 1
            continue
        if m == 0x01 or 0xD0 <= m <= 0xD8:              # značky bez délky
            i += 2
            continue
        delka = int.from_bytes(data[i + 2:i + 4], "big")
        if m in SOF:
            if i + 9 > len(data):
                return None
            h, w = int.from_bytes(data[i + 5:i + 7], "big"), int.from_bytes(data[i + 7:i + 9], "big")
            return (w, h) if w and h else None
        if m == 0xDA or delka < 2:                      # začátek obrazových dat bez rámce = vadný soubor
            return None
        i += 2 + delka
    return None


def get(url, binary=False, tries=4):
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=90) as r:
                data = r.read()
            return data if binary else data.decode("utf-8")
        except (OSError, http.client.HTTPException) as e:   # HTTPException: useknutý prenos (IncompleteRead) nie je OSError
            if isinstance(e, urllib.error.HTTPError) and e.code < 500:   # 403, 404: opakovanie nepomôže, len zaťažuje
                raise
            if attempt == tries - 1:
                raise
            time.sleep(2 * (attempt + 1))


def volume(apu_id):
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, apu_id + ".json")
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8-sig") as f:
                vol = json.load(f)
            if isinstance(vol, dict) and vol.get("name"):
                return vol
        except ValueError:
            pass   # uložená stránka údržby alebo useknutý súbor – stiahnuť raz znova
    data = get(f"{API}/apu/{apu_id}")
    vol = json.loads(data)   # najprv overiť: stránka údržby sa nesmie uložiť ako popis zväzku
    if not (isinstance(vol, dict) and vol.get("name")):
        raise ValueError("namiesto popisu zväzku prišla iná odpoveď")
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(data)
    os.replace(tmp, path)  # atomic, safe when several processes fetch the same volume
    return vol


def tiles_by_order(vol):
    out = {}
    for dao in vol.get("digitalObjects", []):
        for f in dao["files"]:
            if f["type"] == "TILE":
                out[f["order"]] = f["referencedFile"]
    return out


def fetch_image(dzi_url, level_offset=1, out="page.jpg", crop=None, nastroj="auto"):
    """Snímka z dlaždíc deepzoom. nastroj: cesta k ImageMagicku, None = Pillow, „auto“ = podľa obrazky.nastroj()
    (zistí sa ešte pred prvým dopytom na archív)."""
    MAGICK = obrazky.nastroj() if nastroj == "auto" else nastroj
    dzi = ET.fromstring(get(dzi_url))
    ns = {"d": "http://schemas.microsoft.com/deepzoom/2009"}
    ts = int(dzi.get("TileSize"))
    ov = int(dzi.get("Overlap"))
    size = dzi.find("d:Size", ns)
    W, H = int(size.get("Width")), int(size.get("Height"))
    maxlevel = math.ceil(math.log2(max(W, H)))
    level = maxlevel - level_offset
    scale = 2 ** level_offset
    w, h = math.ceil(W / scale), math.ceil(H / scale)
    cols, rows = math.ceil(w / ts), math.ceil(h / ts)
    c0, r0, c1, r1 = 0, 0, cols - 1, rows - 1
    if crop:
        x0, y0, x1, y1 = crop
        c0, c1 = int(x0 * w // ts), min(cols - 1, int(x1 * w // ts))
        r0, r1 = int(y0 * h // ts), min(rows - 1, int(y1 * h // ts))
    base = dzi_url[: -len(".dzi")] + "_files"
    tmp = tempfile.mkdtemp(prefix="aron_")
    try:
        jobs = []
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                jobs.append((c, r, f"{base}/{level}/{c}_{r}.jpg", os.path.join(tmp, f"{c}_{r}.jpg")))

        def dl(job):
            c, r, url, p = job
            with open(p, "wb") as f:
                f.write(get(url, binary=True, tries=6))
            return job

        # 4 vlákna: brzda pustí 10 obrázků za s i tak a víc souběžných dotazů na macOS shazuje překlad adres
        # (URLError [Errno 8] nodename nor servname) u plného rozlišení
        with cf.ThreadPoolExecutor(4) as ex:
            list(ex.map(dl, jobs))
        # a tile with c > 0 (r > 0) carries `ov` extra pixels on its left (top) edge;
        # crop every tile to its own ts x ts cell, then append rows and columns
        if MAGICK is None:
            sloz_pillow(tmp, out, ts, ov, w, h, c0, r0, c1, r1)
            return out, (W, H)
        # po řádcích: jeden příkaz na celou stránku by na Windows přesáhl limit délky příkazové řádky (32 767 znaků)
        row_files = []
        for r in range(r0, r1 + 1):
            args = [MAGICK]
            for c in range(c0, c1 + 1):
                p = os.path.join(tmp, f"{c}_{r}.jpg")
                cw, ch = min(ts, w - c * ts), min(ts, h - r * ts)
                ox, oy = (ov if c > 0 else 0), (ov if r > 0 else 0)
                args += ["(", p, "-crop", f"{cw}x{ch}+{ox}+{oy}", "+repage", ")"]
            row_files.append(os.path.join(tmp, f"row_{r}.miff"))   # MIFF zachová vlastnosti JPEG (podvzorkování barev)
            subprocess.run(args + ["+append", row_files[-1]], check=True)
        subprocess.run([MAGICK, *row_files, "-append", "-quality", "88", out], check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)   # uklidit i při chybě stahování nebo magick
    return out, (W, H)


def sloz_pillow(tmp, out, ts, ov, w, h, c0, r0, c1, r1):
    """To isté skladanie dlaždíc ako ImageMagick vyššie, knižnicou Pillow: každá dlaždica orezaná na svoju bunku ts × ts
    (dlaždica s c > 0 / r > 0 má vľavo / hore navyše `ov` pixelov prekryvu), potom vedľa seba a pod seba."""
    from PIL import Image
    sirky = [min(ts, w - c * ts) for c in range(c0, c1 + 1)]
    vysky = [min(ts, h - r * ts) for r in range(r0, r1 + 1)]
    obraz = None
    y = 0
    for ri, r in enumerate(range(r0, r1 + 1)):
        x = 0
        for ci, c in enumerate(range(c0, c1 + 1)):
            ox, oy = (ov if c > 0 else 0), (ov if r > 0 else 0)
            with Image.open(os.path.join(tmp, f"{c}_{r}.jpg")) as dl:
                kus = dl.crop((ox, oy, ox + sirky[ci], oy + vysky[ri]))
            if obraz is None:
                obraz = Image.new("L" if kus.mode == "L" else "RGB", (sum(sirky), sum(vysky)), "white")
            obraz.paste(kus if kus.mode == obraz.mode else kus.convert(obraz.mode), (x, y))
            x += sirky[ci]
        y += vysky[ri]
    obraz.save(out, "JPEG", quality=88)


def sken(vol, n):
    """Celý sken snímky n (súbor PUBLISHED) jednou požiadavkou; None, keď vo zväzku nie je."""
    for dao in vol.get("digitalObjects", []):
        for f in dao.get("files", []):
            if f.get("type") == "PUBLISHED" and f.get("order") == n:
                return f"{API}/referencedfiles/{f['id']}"
    return None


def fetch_sken(url, level_offset=1, out="page.jpg", crop=None):
    """Stiahne celý sken a z disku urobí výrez a zmenšenie. Vráti (out, (W, H)), alebo None (potom dlaždice).
    Rozmery číta z hlavičky JPEG; výrez a zmenšenie robí cache.odvod (ImageMagick, alebo Pillow)."""
    data = get(url, binary=True)
    if cache.pripona(data) != ".jpg" or not cache.cely(data):
        return None
    rozmer = rozmer_jpeg(data)
    if not rozmer:
        return None
    W, H = rozmer
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    tmp = f"{out}.{os.getpid()}.sken.jpg"
    try:
        with open(tmp, "wb") as f:
            f.write(data)
        if level_offset == 0 and not crop:
            os.replace(tmp, out)   # plné rozlišení: původní sken beze změny (bez dalšího ukládání JPEG)
        elif not cache.odvod(tmp, out, crop, 2 ** level_offset):
            return None
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return out, (W, H)


def bez_snimku(vol, tiles, n):
    """Snímka n vo zväzku nie je: zrozumiteľná hláška namiesto KeyError."""
    if not tiles:
        sys.exit(f"Zväzok „{vol.get('name', '')}“ nemá v ARONe zverejnené snímky (scans: 0) – skús iný zväzok farnosti "
                 "(býva aj samostatný register alebo druhopis), alebo ho nájdi v prehliadači ARON.")
    sys.exit(f"Snímka {n} vo zväzku nie je – zväzok má snímky {min(tiles)}–{max(tiles)} (aron_img.py <apu_id> info).")


SIT = (urllib.error.URLError, ssl.SSLError, ConnectionError, TimeoutError)   # chyby sítě (ne místních souborů)


def chyba_archivu(e):
    """Výpadok na strane ARONu (certifikát, iná stránka namiesto snímky, server neodpovedá): hláška namiesto tracebacku."""
    duvod = getattr(e, "reason", e)
    if isinstance(duvod, ssl.SSLError) or isinstance(e, ET.ParseError):
        sys.exit("ARON: obrázkový server má neplatný certifikát alebo namiesto snímky vracia inú stránku – chyba na strane "
                 f"archívu ({type(duvod).__name__}). Skús to neskôr; info a link fungujú ďalej, zväzky sa dajú plánovať. "
                 "Kontrolu certifikátu nevypínaj.")
    if isinstance(e, urllib.error.HTTPError):
        sys.exit(f"ARON vrátil chybu HTTP {e.code} – chyba na strane archívu, skús to neskôr.")
    sys.exit(f"ARON neodpovedá ({duvod}) – skús to neskôr.")


BEZ_SKENU = "RODOKMEN_ARON_BEZ_SKENU"   # nástroj spuštěný znovu v .venv-obrazky už celý sken nezkouší (nešel)


def over_argumenty(a):
    """Čísla a výrez skontrolovať skôr, než ide na archív prvý dopyt."""
    if a[0] in ("info", "svazek"):
        return
    cisla = a[1:2] if a[0] == "link" else a[:2]
    if not cisla or not all(c.isdigit() for c in cisla):
        sys.exit("Číslo snímky a úroveň musia byť celé čísla: aron_img.py <apu_id> <snimek> [uroven] … alebo <apu_id> link <snimek>")
    if a[0] != "link" and len(a) > 3:
        try:
            x0, y0, x1, y1 = (float(v) for v in a[3].split(","))
            ok = 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1
        except ValueError:
            ok = False
        if not ok:
            sys.exit(f"Výrez {a[3]} musia byť štyri zlomky strany x0,y0,x1,y1 v rozsahu 0..1 (x0 < x1, y0 < y1).")


def main():
    if len(sys.argv) < 3 or sys.argv[1] in ("-h", "--help"):
        sys.exit(__doc__)
    apu = sys.argv[1]
    over_argumenty(sys.argv[2:])
    try:
        vol = volume(apu)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            sys.exit(f"Zväzok {apu} v ARONe nie je (HTTP 404) – skontroluj apu_id (celé id z aron_search.py); "
                     "niektoré zväzky z hľadania ARON samotný nezverejňuje, skús iný zväzok farnosti.")
        chyba_archivu(e)
    except SIT + (ValueError,) as e:
        chyba_archivu(e)
    tiles = tiles_by_order(vol)
    if sys.argv[2] == "info":
        print(vol["name"], "|", vol.get("description"))
        print("scans:", len(tiles))
        sys.exit(0)
    if sys.argv[2] == "svazek":
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        path = os.path.join(root, "data", "svazky.json")
        import svazky
        fond, _, rest = vol["name"].partition(": ")
        svazky.zapis(path, apu[:8], dict(archiv=fond if rest else "", portal="ARON", svazek=rest or vol["name"],
                                         popis=(vol.get("description") or "")[:300], snimku=len(tiles),
                                         url=f"https://aron.vychodoceskearchivy.cz/apu/{vol['id']}"), totoznost=vol["id"])
        sys.exit(0)
    if sys.argv[2] == "link":
        n = int(sys.argv[3])
        dao = (vol.get("digitalObjects") or [{}])[0]
        pub = [f for f in dao.get("files", []) if f["type"] == "PUBLISHED" and f["order"] == n]
        if not pub:
            bez_snimku(vol, tiles, n)
        print(f"https://aron.vychodoceskearchivy.cz/apu/{apu}/dao/{dao['id']}/file/{pub[0]['id']}")
        sys.exit(0)
    n = int(sys.argv[2])
    lo = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    out = sys.argv[4] if len(sys.argv) > 4 else f"{apu[:8]}_{n:04d}.jpg"
    crop = tuple(float(v) for v in sys.argv[5].split(",")) if len(sys.argv) > 5 else None
    if n not in tiles:
        bez_snimku(vol, tiles, n)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    # ImageMagick, nebo Pillow – zjistit PŘED stažením obrázku: bez obou skončí hláškou a na archiv nic nejde;
    # Pillow v .venv-obrazky spustí nástroj znovu (popis svazku je už na disku, archiv se nezatíží).
    # Úroveň 0 bez výřezu nepotřebuje nic – sken se uloží beze změny.
    nastroj = "auto" if lo == 0 and not crop else obrazky.nastroj()
    vysledek = None
    if sken(vol, n) and not os.environ.get(BEZ_SKENU):
        try:
            vysledek = fetch_sken(sken(vol, n), lo, out, crop)
        except SIT:
            vysledek = None
        if not vysledek:
            print("Celý sken sa nedá stiahnuť – skúšam dlaždice (pomalšie).", file=sys.stderr)
    if not vysledek and nastroj == "auto":
        os.environ[BEZ_SKENU] = "1"   # dlaždice se skládají – kdyby se nástroj spustil znovu s Pillow, sken už nezkoušet
        nastroj = obrazky.nastroj()
    try:
        path, dims = vysledek or fetch_image(tiles[n], lo, out, crop, nastroj)
    except SIT + (ET.ParseError,) as e:
        chyba_archivu(e)
    print(path, "full size", dims)


if __name__ == "__main__":
    main()
