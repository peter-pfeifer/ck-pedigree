#!/usr/bin/env python3
"""Snímka matriky vo formáte Zoomify (SOA Litoměřice) v plnom rozlíšení – bez prehliadača a bez cookies.

ZA Opava (images.archives.cz) od novembra 2026 nástroje nepúšťa (robots.txt, obrázky HTTP 403/404) – snímky
odtiaľ ukladaj z prehliadača snímok (reference/portaly.md, ZA Opava; Claude in Chrome).

Použitie (z koreňa projektu):
  soal_zoomify.py <cesta alebo adresa> <zmenseni> <vystup.jpg>
    (SOA Litoměřice koncom októbra 2026 zmenil cesty na …/CZ-214000010/NAD-<číslo>/dao/images/… – dávaj celú adresu)
    cesta     = staršie adresy SOA Litoměřice: časť adresy obrázka za „…/CZ-214000010/matriky/“, vezmi ju raz
                z prehliadača: v digitálnej bádateľni otvor snímku a v sieťovej prevádzke nájdi požiadavku na
                https://images.soalitomerice.cz/ximage/matriky/zoomify/cz/archives/CZ-214000010/matriky/<cesta>/ImageProperties.xml
                (ďalšie snímky tej istej knihy majú rovnakú cestu, líšia sa len číslom obrázka)
    adresa    = celá adresa obrázka začínajúca https:// (s „/ImageProperties.xml“ na konci aj bez), napr.
                https://images.soalitomerice.cz/ximage/matriky/zoomify/cz/archives/CZ-214000010/NAD-<číslo>/dao/images/<priečinok>/<uuid>.jpg
    zmenseni  = 0 plné rozlíšenie (na čítanie a výrez), 1 polovičné (na orientáciu), 2 štvrtinové
POZOR: aplikácia digi.soalitomerice.cz po ~100 rýchlych požiadavkách zablokuje prístup na 30 minút. Prehliadačom len
nájdi knihu a cestu k obrázkom, snímky potom sťahuj týmto nástrojom po jednej.
"""
import glob, math, os, re, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.parse, urllib.request
import concurrent.futures as cf
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import slusne  # noqa: E402 – brzda proti zablokování archivem (společný limit dotazů, tools/slusne.py)
for _s in (sys.stdout, sys.stderr):   # UTF-8 výstup i na Windows bez -X utf8 (cp1250 neumí třeba „→“)
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

BASE = "https://images.soalitomerice.cz/ximage/matriky/zoomify/cz/archives/CZ-214000010/matriky/"
HOSTS = ("images.soalitomerice.cz",)   # jen obrázkový server archivu (snímky zpracovává ImageMagick); ZA Opava ne (výše)


def magick():
    """Cesta k ImageMagicku; keď chýba, skončí hneď (pred sťahovaním) zrozumiteľnou hláškou."""
    m = (shutil.which("magick") or next(iter(sorted(glob.glob(r"C:\Program Files\ImageMagick*\magick.exe"))), None)
         or (os.name != "nt" and shutil.which("convert")))   # ImageMagick 6 bez magick; na Windows je convert.exe jiný program
    if not m:
        sys.exit("Chýba ImageMagick (príkaz magick). Nainštaluj ho (macOS: brew install imagemagick, "
                 "Windows: winget install ImageMagick.ImageMagick a reštart Claude Code) a spusti nástroj znova.")
    return m


def get(url):
    err = None
    for _ in range(3):
        try:
            return urllib.request.urlopen(url, timeout=30).read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 429, 503):   # archiv odmítá – nezkoušet znovu, web v brzdě zastavit (i u obrázků)
                host = urllib.parse.urlsplit(url).hostname
                slusne.zastav(host, f"HTTP {e.code} u snímku")
                sys.exit(f"Archív odmietol snímku (HTTP {e.code}) – web {host} je v brzde zastavený. Dnes s ním prestaň "
                         "a skús to inokedy; snímky, ktoré teraz potrebuješ, nech uloží používateľ v prehliadači.")
            if e.code == 404:   # neopakovat: špatná cesta, nebo archiv nástroj odmítá (prohlížeč ten snímek načte)
                sys.exit(f"Snímka sa nenašla (HTTP 404): {url[:160]}\nSkontroluj, že je to celá adresa obrázka z prehliadača "
                         "(cesty sa menia, aj prípona .JPG). Keď ju prehliadač načíta a nástroj nie, archív nástroj odmieta – "
                         "skonči a snímku ulož z prehliadača (reference/portaly.md).")
            time.sleep(1)
            err = e
        except Exception as e:
            time.sleep(1)
            err = e
    raise err


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    arg = sys.argv[1].strip().removesuffix("/ImageProperties.xml").strip("/")
    base = arg if arg.startswith("http") else BASE + arg
    if urllib.parse.urlsplit(base).hostname in ("images.archives.cz", "digi.archives.cz"):
        sys.exit("ZA Opava od novembra 2026 nástroje nepúšťa (robots.txt, obrázky HTTP 403/404). Snímku ulož "
                 "v Claude in Chrome – snímka obrazovky alebo cache.py z-chromu (reference/portaly.md, ZA Opava).")
    if urllib.parse.urlsplit(base).scheme != "https" or urllib.parse.urlsplit(base).hostname not in HOSTS:
        sys.exit(f"Adresa musí byť https:// na serveri archívu ({', '.join(HOSTS)}), nie {base[:80]}")
    red, out = int(sys.argv[2]), sys.argv[3]
    MAGICK = magick()
    x = get(base + "/ImageProperties.xml").decode()
    W, H, T = (int(re.search(fr'{k}="(\d+)"', x).group(1)) for k in ("WIDTH", "HEIGHT", "TILESIZE"))
    dims, w, h = [], W, H   # úrovně Zoomify od nejmenší po plné rozlišení
    while True:
        dims.append((w, h))
        if w <= T and h <= T:
            break
        w, h = (w + 1) // 2, (h + 1) // 2
    dims = dims[::-1]
    counts = [math.ceil(a / T) * math.ceil(b / T) for a, b in dims]
    L = len(dims) - 1 - red
    w, h = dims[L]
    nx, ny = math.ceil(w / T), math.ceil(h / T)
    start = sum(counts[:L])
    d = tempfile.mkdtemp(dir=os.path.dirname(os.path.abspath(out)))
    try:   # dočasnou složku uklidit i při výpadku sítě nebo chybě ImageMagicku
        def tile(yx):
            y, xx = yx
            g = (start + y * nx + xx) // 256
            f = os.path.join(d, f"{y:03d}_{xx:03d}.jpg")
            with open(f, "wb") as fh:
                fh.write(get(f"{base}/TileGroup{g}/{L}-{xx}-{y}.jpg"))
        with cf.ThreadPoolExecutor(4) as ex:   # 4 souběžně: několikrát rychlejší, server archivu nezatěžuje víc než 4 prohlížeče
            list(ex.map(tile, [(y, xx) for y in range(ny) for xx in range(nx)]))
        # řádky dlaždic +append, pak řádky pod sebe -append (montage na ImageMagicku 7.1.2 padá bez písma);
        # krátká jména (cwd=d) a po řádcích: celá stránka v jednom příkazu by na Windows přesáhla limit příkazové řádky
        rows = []
        for y in range(ny):
            rows.append(f"row{y:03d}.miff")   # MIFF zachová vlastnosti JPEG (podvzorkování barev)
            subprocess.run([MAGICK, *[f"{y:03d}_{xx:03d}.jpg" for xx in range(nx)], "+append", rows[-1]], check=True, cwd=d)
        subprocess.run([MAGICK, *rows, "-append", "-crop", f"{w}x{h}+0+0", "+repage", "-quality", "88",
                        os.path.abspath(out)], check=True, cwd=d)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print(out, w, h)


if __name__ == "__main__":
    main()
