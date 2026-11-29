#!/usr/bin/env python3
"""Výřez zápisu ze staženého snímku stránky (z jakéhokoli portálu).

Použití:
  vyrez.py <snimek.jpg> <klic> [x0,y0,x1,y1] [--kontrast]
      x0..y1 = oblast zápisu jako zlomky šířky a výšky stránky (0..1); bez nich se bere celá stránka.
      Uloží zdroje/<klic>.jpg (plné rozlišení) a vyrezy/<klic>.jpg (zmenšeno na max. 1800 px pro web).
      --kontrast = vybledlý zápis: šedá škála, papír vybělit a písmo ztmavit (obojí ve zdroje/ i vyrezy/).

Výřez dělejte velkoryse: celý zápis včetně hlavičky sloupců, okrajových poznámek a podpisů.
Používá ImageMagick (příkaz `magick`); keď na počítači nie je, knižnicu Pillow (tools/obrazky.py).
"""
import os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I nepridá priečinok nástroja
import obrazky
for _s in (sys.stdout, sys.stderr):   # UTF-8 výstup i na Windows bez -X utf8 (cp1250 neumí třeba „→“)
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Vybledlé snímky: nejsvětlejších 35 % pixelů (papír) do bílé, nejtmavší 2 % do černé. Řídí se rozložením jasu,
# takže funguje i vedle tmavých předtištěných linek (pevné -level by tam písmo skoro nezměnilo).
KONTRAST = ["-colorspace", "Gray", "-contrast-stretch", "2%x35%"]


def main():
    kontrast = "--kontrast" in sys.argv
    args = [a for a in sys.argv[1:] if a != "--kontrast"]
    if len(args) < 2:
        sys.exit(__doc__)
    src, key = args[0], args[1]
    MAGICK = obrazky.nastroj()   # None = Pillow (bez ImageMagicku)
    full = os.path.join(ROOT, "zdroje", key + ".jpg")
    small = os.path.join(ROOT, "vyrezy", key + ".jpg")
    if os.path.realpath(src) in (os.path.realpath(full), os.path.realpath(small)):   # jinak by se vstup přepsal výřezem (realpath: /var = /private/var na macOS)
        sys.exit(f"Vstup {src} je zároveň výstup výřezu – nástroj by ho přepsal a další oprava by ořezávala už "
                 "oříznutý obrázek. Výřez dělej ze snímku celé stránky (pracovni/…, nebo cache.py najdi <adresa>); "
                 "když máš jen tento soubor, zkopíruj ho nejdřív do pracovni/ a výřez udělej z kopie.")
    os.makedirs(os.path.dirname(full), exist_ok=True)
    os.makedirs(os.path.dirname(small), exist_ok=True)
    if MAGICK is None:
        vyrez_pillow(src, args[2] if len(args) > 2 else None, kontrast, full, small)
        return
    cmd = [MAGICK, src, "-auto-orient"]   # fotky z mobilu: otočit podle EXIF (EXIF i s GPS pak smaže +profile, barevný profil ICC zůstane)
    if len(args) > 2:
        x0, y0, x1, y1 = (float(v) for v in args[2].split(","))
        if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):   # pixely by ImageMagick jen varoval a uložil celou stránku
            sys.exit(f"Oblast {args[2]} musí být zlomky 0..1 (x0 < x1, y0 < y1), ne pixely – "
                     "např. 0.1,0.25,0.9,0.6 = od 10 % do 90 % šířky a od 25 % do 60 % výšky.")
        w, h = (int(v) for v in subprocess.run([MAGICK, src + "[0]", "-auto-orient", "-format", "%w %h", "info:"],
                                                capture_output=True, text=True, check=True).stdout.split())
        cmd += ["-crop", f"{round((x1 - x0) * w)}x{round((y1 - y0) * h)}+{round(x0 * w)}+{round(y0 * h)}", "+repage"]
    if kontrast:
        cmd += KONTRAST
    subprocess.run(cmd + ["+profile", "!icc,*", "+set", "comment", "-quality", "90", full], check=True)
    subprocess.run([MAGICK, full, "-resize", "1800x1800>", "-quality", "85", small], check=True)
    print("uloženo:", full, "a", small, "(zvýšený kontrast – poznamenej to v přepisu)" if kontrast else "")


def oblast(text):
    x0, y0, x1, y1 = (float(v) for v in text.split(","))
    if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
        sys.exit(f"Oblast {text} musí být zlomky 0..1 (x0 < x1, y0 < y1), ne pixely – "
                 "např. 0.1,0.25,0.9,0.6 = od 10 % do 90 % šířky a od 25 % do 60 % výšky.")
    return x0, y0, x1, y1


def vyrez_pillow(src, area, kontrast, full, small):
    """To isté ako príkazy ImageMagicku vyššie, cez Pillow (tools/obrazky.py)."""
    im = obrazky.otvor(src)
    if area:
        x0, y0, x1, y1 = oblast(area)
        w, h = im.size
        l, t = round(x0 * w), round(y0 * h)
        icc = im.info.get("icc_profile")
        im = im.crop((l, t, l + round((x1 - x0) * w), t + round((y1 - y0) * h)))
        if icc:
            im.info["icc_profile"] = icc
    if kontrast:
        im = obrazky.kontrast(im)
    obrazky.uloz_jpg(im, full, 90)
    obrazky.uloz_jpg(obrazky.zmensi(im, 1800), small, 85)
    print("uloženo:", full, "a", small, "(zvýšený kontrast – poznamenej to v přepisu)" if kontrast else "",
          "[Pillow]")


if __name__ == "__main__":
    main()
