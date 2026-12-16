#!/usr/bin/env python3
"""Spoločné spracovanie obrázkov pre vyrez.py, ramecek.py a overit.py (ck-pedigree).

Predvolene sa používa ImageMagick (príkaz `magick`, na macOS a Linuxe aj starší `convert`). Keď na počítači nie je
(napríklad sa nedá nainštalovať), nástroje použijú knižnicu Pillow:
  * ak ju Python už má, hneď,
  * inak ju pri prvom použití nainštalujú do prostredia .venv-obrazky v koreni projektu (jednorazovo, potrebuje
    internet) a odvtedy sa spúšťajú v ňom.
Vynútenie: premenná prostredia RODOKMEN_OBRAZKY=pillow (aj keď ImageMagick je) alebo RODOKMEN_OBRAZKY=magick.

Pillow robí to isté ako príkazy ImageMagicku v nástrojoch: otočenie podľa EXIF, orez podľa zlomkov, zvýšenie
kontrastu (ako -colorspace Gray -contrast-stretch 2%x35%), zmenšenie, rámčeky; EXIF (aj GPS) sa neuloží,
farebný profil ICC zostane.
"""
import glob
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENV = os.path.join(ROOT, ".venv-obrazky")
VENV_PY = os.path.join(VENV, "Scripts", "python.exe") if os.name == "nt" else os.path.join(VENV, "bin", "python")
CERVENA = "#d7302a"


def over_kluc(kluc):
    """Kľúč výrezu je meno súboru vo vyrezy/ a zdroje/: len písmená bez diakritiky, číslice, _ a -. Inak skončí –
    „../../x“ by zapísal mimo projektu."""
    if not (isinstance(kluc, str) and re.fullmatch(r"[A-Za-z0-9_-]+", kluc)):
        sys.exit(f"Kľúč „{kluc}“ sa nedá použiť – len písmená bez diakritiky, číslice, _ a - "
                 "(napr. holice_krest_jan_novak_1890). Nič som nezapísal.")
    return kluc


def najdi_magick():
    """Cesta k ImageMagicku, alebo None."""
    return (shutil.which("magick") or next(iter(sorted(glob.glob(r"C:\Program Files\ImageMagick*\magick.exe"))), None)
            or (os.name != "nt" and shutil.which("convert")) or None)   # na Windows je convert.exe iný program


def nastroj():
    """Cesta k ImageMagicku, alebo None = použije sa Pillow (vtedy zabezpečí, že Pillow je k dispozícii –
    v prípade potreby nástroj spustí znova v prostredí .venv-obrazky a skončí)."""
    volba = os.environ.get("RODOKMEN_OBRAZKY", "").strip().lower()
    m = najdi_magick()
    if volba == "magick":
        if not m:
            sys.exit("RODOKMEN_OBRAZKY=magick, ale ImageMagick (príkaz magick) na počítači nie je.")
        return m
    if m and volba != "pillow":
        return m
    zabezpec_pillow()
    return None


def prikaz_instalacie():
    if os.name == "nt":
        return "python -m venv .venv-obrazky && .venv-obrazky\\Scripts\\python -m pip install pillow"
    return "python3 -m venv .venv-obrazky && .venv-obrazky/bin/python -m pip install pillow"


def _ma_pillow(python):
    return subprocess.run([python, "-c", "import PIL"], capture_output=True).returncode == 0


def zabezpec_pillow():
    try:
        import PIL  # noqa: F401
        return
    except ImportError:
        pass
    if os.path.realpath(sys.prefix) == os.path.realpath(VENV):
        sys.exit("V prostredí .venv-obrazky chýba Pillow. V koreni projektu spusti: " + prikaz_instalacie())
    if not (os.path.isfile(VENV_PY) and _ma_pillow(VENV_PY)):
        print("ImageMagick na počítači nie je – obrázky spracuje knižnica Pillow. Inštalujem ju jednorazovo "
              "do .venv-obrazky v projekte (potrebuje internet)…", file=sys.stderr, flush=True)
        try:
            if not os.path.isfile(VENV_PY):
                subprocess.run([sys.executable, "-m", "venv", VENV], check=True)
            subprocess.run([VENV_PY, "-m", "pip", "install", "-q", "--disable-pip-version-check", "pillow"], check=True)
        except (subprocess.CalledProcessError, OSError) as e:
            sys.exit(f"Pillow sa nepodarilo nainštalovať ({e}). Buď nainštaluj ImageMagick (macOS: brew install "
                     "imagemagick, Windows: winget install ImageMagick.ImageMagick), alebo v koreni projektu ručne: "
                     + prikaz_instalacie())
    # ten istý nástroj s rovnakými argumentmi znova, tentoraz v prostredí s Pillow
    sys.stdout.flush()
    r = subprocess.run([VENV_PY, "-I", "-X", "utf8", os.path.abspath(sys.argv[0])] + sys.argv[1:])
    sys.exit(r.returncode)


# ---------- operácie cez Pillow ----------

def otvor(cesta, otoc=True):
    """Prvý snímok obrázka; otoc = podľa EXIF (fotky z mobilu), ako -auto-orient."""
    from PIL import Image, ImageOps
    im = Image.open(cesta)
    im.seek(0)
    icc = im.info.get("icc_profile")
    if otoc:
        im = ImageOps.exif_transpose(im)
    im.load()
    if icc:
        im.info["icc_profile"] = icc
    return im


def kontrast(im):
    """Vybledlý zápis: šedá škála, najtmavšie 2 % pixelov do čiernej, najsvetlejších 35 % (papier) do bielej –
    rovnako ako ImageMagick -colorspace Gray -contrast-stretch 2%x35%."""
    g = im.convert("L")
    hist = g.histogram()
    n = sum(hist)

    def hodnota(podiel):
        s = 0
        for v, c in enumerate(hist):
            s += c
            if s >= podiel * n:
                return v
        return 255

    tma, svetlo = hodnota(0.02), hodnota(1 - 0.35)
    if svetlo <= tma:
        return g
    return g.point(lambda v: 0 if v <= tma else 255 if v >= svetlo else round((v - tma) * 255 / (svetlo - tma)))


def zmensi(im, najviac):
    """Zmenší, len ak je obrázok väčší (ako -resize 1800x1800>)."""
    from PIL import Image
    im = im.copy()
    im.thumbnail((najviac, najviac), Image.LANCZOS)
    return im


def na_sirku(im, sirka):
    """Zmení šírku na presnú hodnotu (zväčší aj zmenší, pomer strán zostane) – ako -resize 1900x."""
    from PIL import Image
    w, h = im.size
    return im.resize((sirka, max(1, round(h * sirka / w))), Image.LANCZOS)


def uloz_jpg(im, cesta, kvalita):
    """JPEG bez EXIF a komentárov; farebný profil ICC zostane (len pri farebnom obrázku)."""
    icc = im.info.get("icc_profile")
    if im.mode not in ("RGB", "L"):
        im = im.convert("RGB")
    extra = {"icc_profile": icc} if icc and im.mode == "RGB" else {}
    im.save(cesta, "JPEG", quality=kvalita, **extra)


def ramceky(im, boxy):
    """Červené rámčeky (zlomky 0..1) – hrúbka ako v ramecek.py (max(3, šírka/400))."""
    from PIL import ImageDraw
    im = im.convert("RGB")
    w, h = im.size
    d = ImageDraw.Draw(im)
    for x0, y0, x1, y1 in boxy:
        d.rectangle((round(x0 * w), round(y0 * h), round(x1 * w), round(y1 * h)), outline=CERVENA, width=max(3, w // 400))
    return im
