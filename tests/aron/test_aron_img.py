#!/usr/bin/env python3
"""Testy pre tools/aron_img.py bez ImageMagicku (ck-pedigree 0.14.6) – bez siete.

Z koreňa repozitára, Pythonom, ktorý má Pillow (na skúšobné obrázky; napr. python3 -m venv /tmp/v && /tmp/v/bin/pip
install pillow, alebo .venv-obrazky z projektu):
  /tmp/v/bin/python -I tests/aron/test_aron_img.py skills/ck-pedigree/tools      (Windows: … -I -X utf8 …)
Nástroj beží s RODOKMEN_OBRAZKY=pillow, takže test ide aj tam, kde ImageMagick je. Zámerne pokazené skladanie dlaždíc
(prekryv ignorovaný) test zachytí – čiary za hranicami dlaždíc sa posunú o ~1 px.
Nástroj aj jeho moduly sa skopírujú do dočasného projektu. Archív sa nahradí podvrhnutou funkciou get() – nič sa
nesťahuje. Obrázky, zväzok a dlaždice sú vymyslené. Testuje:
  * rozmery z hlavičky JPEG bez knižníc,
  * úroveň 0 bez výrezu: uloží presne stiahnuté bajty a nepotrebuje Pillow ani ImageMagick,
  * zmenšenie a výrez cez Pillow (cache.odvod), skladanie dlaždíc cez Pillow (prekryv, okraje, polohy),
  * poradie: o nástroji (ImageMagick / Pillow) sa rozhodne skôr, než ide na archív prvý dotaz na obrázok.
"""
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tempfile

try:
    from PIL import Image, ImageDraw
except ImportError:
    sys.exit("Test potrebuje Pillow – spusti ho Pythonom z .venv-obrazky (pozri hlavičku súboru).")

TOOLS = os.path.abspath(sys.argv[1])
VYSLEDKY = []


def ma(nazov, ok, detail=""):
    ok = bool(ok)
    VYSLEDKY.append(ok)
    print(("OK  " if ok else "CHYBA ") + nazov + ("" if ok else f"\n    {str(detail)[-1500:]}"))


def skusobny(w, h):
    """Farebné kvadranty + čierny štvorec na známom mieste – posun pri skladaní by ho premiestnil."""
    im = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w // 2, h // 2), fill=(200, 40, 40))
    d.rectangle((w // 2, 0, w, h // 2), fill=(40, 160, 40))
    d.rectangle((0, h // 2, w // 2, h), fill=(40, 40, 200))
    d.rectangle((int(w * 0.62), int(h * 0.71), int(w * 0.62) + 12, int(h * 0.71) + 12), fill=(0, 0, 0))
    for x in CIARY_X:                     # tenké čiary za hranicami dlaždíc: posun o 1 px sa prejaví
        d.rectangle((x, 0, x + 1, h), fill=(0, 0, 0))
    for y in CIARY_Y:
        d.rectangle((0, y, w, y + 1), fill=(0, 0, 0))
    return im


CIARY_X, CIARY_Y = (100, 300, 600), (100, 300, 450)


def teziste(im, smer, stred, okno=6):
    """Poloha tmavej čiary (na desatiny pixela) v okne okolo `stred`: ťažisko tmavosti priemeru stĺpcov / riadkov."""
    g = im.convert("L")
    w, h = g.size
    px = g.load()
    if smer == "x":
        hodnoty = {x: sum(255 - px[x, y] for y in range(h)) / h for x in range(max(0, stred - okno), min(w, stred + okno + 1))}
    else:
        hodnoty = {y: sum(255 - px[x, y] for x in range(w)) / w for y in range(max(0, stred - okno), min(h, stred + okno + 1))}
    pozadie = min(hodnoty.values())
    vahy = {k: v - pozadie for k, v in hodnoty.items()}
    return sum(k * v for k, v in vahy.items()) / (sum(vahy.values()) or 1)


def ciary_sedia(im, vzor, mierka):
    """Každá čiara je v zloženom obrázku na tom istom mieste ako vo vzore (rozdiel ťažísk < 0,35 px)."""
    odch = []
    for smer, ciary in (("x", CIARY_X), ("y", CIARY_Y)):
        for c in ciary:
            k = round(c / mierka)
            odch.append(abs(teziste(im, smer, k) - teziste(vzor, smer, k)))
    return max(odch) < 0.35, [round(o, 2) for o in odch]


def jpeg_bajty(im, **kw):
    b = io.BytesIO()
    im.save(b, "JPEG", quality=95, **kw)
    return b.getvalue()


def rozdiel(a, b):
    """Priemerný rozdiel pixelov dvoch rovnako veľkých obrázkov (0–255)."""
    a, b = a.convert("RGB"), b.convert("RGB")
    pa, pb = a.tobytes(), b.tobytes()
    return sum(abs(x - y) for x, y in zip(pa, pb)) / len(pa)


def stvorec(im, d=3):
    """Stred čierneho štvorca ako zlomok šírky a výšky (prah 25 – modrá plocha má jas ~58, nesmie sa počítať).
    Bod štvorca je tmavý aj 3 px šikmo do všetkých strán – tenká čiara (2 px) ani ich kríženie taký nie je."""
    g = im.convert("L")
    w, h = g.size
    px = g.load()
    body = [(x, y) for y in range(d, h - d) for x in range(d, w - d)
            if all(px[x + dx, y + dy] < 25 for dx in (-d, 0, d) for dy in (-d, 0, d) if dx and dy or not (dx or dy))]
    if not body:
        return None
    return (sum(x for x, _ in body) / len(body) / w, sum(y for _, y in body) / len(body) / h)


tmp = tempfile.mkdtemp(prefix="aron_img_")
try:
    os.makedirs(os.path.join(tmp, "tools"))
    os.makedirs(os.path.join(tmp, "pracovni"))
    for n in ("aron_img.py", "cache.py", "obrazky.py", "slusne.py"):
        shutil.copy(os.path.join(TOOLS, n), os.path.join(tmp, "tools"))
    sys.path.insert(0, os.path.join(tmp, "tools"))
    os.environ["RODOKMEN_OBRAZKY"] = "pillow"     # Pillow aj tam, kde ImageMagick je
    import aron_img  # noqa: E402
    import cache  # noqa: E402

    # 1. rozmery z hlavičky JPEG
    zaklad = skusobny(700, 500)
    sken = jpeg_bajty(zaklad)
    ma("rozmer_jpeg: základný JPEG 700 × 500", aron_img.rozmer_jpeg(sken) == (700, 500), aron_img.rozmer_jpeg(sken))
    ma("rozmer_jpeg: progresívny JPEG", aron_img.rozmer_jpeg(jpeg_bajty(zaklad, progressive=True)) == (700, 500))
    ma("rozmer_jpeg: JPEG s EXIF pred rámcom", aron_img.rozmer_jpeg(jpeg_bajty(zaklad, exif=b"Exif\x00\x00" + b"\x00" * 40))
       == (700, 500))
    for nazov, data in (("GIF", b"GIF89a" + b"\x00" * 50), ("useknutý JPEG", sken[:20]), ("prázdne", b"")):
        ma(f"rozmer_jpeg: {nazov} → None", aron_img.rozmer_jpeg(data) is None)

    # 2. celý sken: úroveň 0 bez úprav, úroveň 1 a výrez cez Pillow
    volania = []

    def podvrh(url, binary=False, tries=4):
        volania.append(url)
        return podvrh.data[url]
    podvrh.data = {"https://x/sken/1": sken}
    aron_img.get = podvrh
    out0 = os.path.join(tmp, "pracovni", "s0.jpg")
    vys = aron_img.fetch_sken("https://x/sken/1", 0, out0)
    ma("úroveň 0: presne stiahnuté bajty, rozmery z hlavičky", vys == (out0, (700, 500))
       and hashlib.sha256(open(out0, "rb").read()).digest() == hashlib.sha256(sken).digest(), vys)
    out1 = os.path.join(tmp, "pracovni", "s1.jpg")
    vys = aron_img.fetch_sken("https://x/sken/1", 1, out1)
    with Image.open(out1) as im:
        ma("úroveň 1 (Pillow): polovičná veľkosť 350 × 250, obraz sedí", vys and im.size == (350, 250)
           and rozdiel(im, zaklad.resize((350, 250))) < 6, (vys, im.size))
    outv = os.path.join(tmp, "pracovni", "sv.jpg")
    vys = aron_img.fetch_sken("https://x/sken/1", 0, outv, (0.5, 0.5, 1.0, 1.0))
    with Image.open(outv) as im:
        ma("výrez pravý dolný štvrtok (Pillow): 350 × 250, čierny štvorec na svojom mieste", vys and im.size == (350, 250)
           and stvorec(im) and abs(stvorec(im)[0] - (0.62 * 700 + 6 - 350) / 350) < 0.03
           and abs(stvorec(im)[1] - (0.71 * 500 + 6 - 250) / 250) < 0.03, (im.size, stvorec(im)))
    podvrh.data["https://x/sken/zly"] = b"<html>chyba</html>"
    ma("sken nie je JPEG (chybová stránka) → None, pokračuje sa dlaždicami",
       aron_img.fetch_sken("https://x/sken/zly", 0, os.path.join(tmp, "pracovni", "z.jpg")) is None)

    # 3. dlaždice deepzoom skladané cez Pillow (prekryv 1 px, neúplné okrajové dlaždice)
    W, H, TS, OV = 700, 500, 256, 1
    maxlevel = 10   # ceil(log2(700))
    dzi = (f'<?xml version="1.0"?><Image xmlns="http://schemas.microsoft.com/deepzoom/2009" TileSize="{TS}" '
           f'Overlap="{OV}" Format="jpg"><Size Width="{W}" Height="{H}"/></Image>')
    podvrh.data["https://x/dz/1.dzi"] = dzi
    for lo in (0, 1):
        w, h = -(-W // 2 ** lo), -(-H // 2 ** lo)
        uroven = zaklad.resize((w, h)) if lo else zaklad
        for r in range(-(-h // TS)):
            for c in range(-(-w // TS)):
                box = (max(0, c * TS - OV), max(0, r * TS - OV), min(w, (c + 1) * TS + OV), min(h, (r + 1) * TS + OV))
                podvrh.data[f"https://x/dz/1_files/{maxlevel - lo}/{c}_{r}.jpg"] = jpeg_bajty(uroven.crop(box))
        out = os.path.join(tmp, "pracovni", f"d{lo}.jpg")
        vys = aron_img.fetch_image("https://x/dz/1.dzi", lo, out, None, None)
        with Image.open(out) as im:
            s = stvorec(im, 3 if lo == 0 else 2)
            sedia, odch = ciary_sedia(im, uroven, 2 ** lo)
            ma(f"dlaždice úroveň {lo} (Pillow): {w} × {h}, bez pásov a posunov (čiary na desatinu px)",
               vys == (out, (W, H)) and im.size == (w, h) and rozdiel(im, uroven) < 6 and sedia
               and s and abs(s[0] - (0.62 * W + 6) / W) < 0.02 and abs(s[1] - (0.71 * H + 6) / H) < 0.02,
               (vys, im.size, rozdiel(im, uroven), s, odch))
    out = os.path.join(tmp, "pracovni", "dv.jpg")
    vys = aron_img.fetch_image("https://x/dz/1.dzi", 0, out, (0.6, 0.6, 0.9, 0.9), None)
    with Image.open(out) as im:
        ma("dlaždice s výrezom: len potrebné dlaždice (stĺpce 1–2, riadok 1 → 444 × 244)", im.size == (TS + 700 - 2 * TS, 500 - TS)
           and vys == (out, (W, H)), im.size)

    # 4. poradie v main(): nástroj sa zisťuje pred prvým dotazom na obrázok
    vol = {"name": "Testovací zväzok", "digitalObjects": [{"id": "d", "files": [
        {"type": "TILE", "order": 1, "referencedFile": "https://x/dz/1.dzi"},
        {"type": "PUBLISHED", "order": 1, "id": "1"}]}]}
    aron_img.volume = lambda apu: vol
    podvrh.data[f"{aron_img.API}/referencedfiles/1"] = sken
    povodny_nastroj = aron_img.obrazky.nastroj

    def bez_nastroja():
        raise SystemExit("ani ImageMagick, ani Pillow")
    aron_img.obrazky.nastroj = bez_nastroja
    volania.clear()
    sys.argv = ["aron_img.py", "00000000-test", "1", "1", os.path.join(tmp, "pracovni", "m1.jpg")]
    try:
        aron_img.main()
        koniec = None
    except SystemExit as e:
        koniec = str(e)
    ma("úroveň 1 bez nástroja: hláška skôr, než ide dotaz na archív", koniec == "ani ImageMagick, ani Pillow"
       and not volania, (koniec, volania))
    volania.clear()
    out = os.path.join(tmp, "pracovni", "m0.jpg")
    sys.argv = ["aron_img.py", "00000000-test", "1", "0", out]
    try:
        aron_img.main()
        koniec = None
    except SystemExit as e:
        koniec = str(e)
    ma("úroveň 0 bez nástroja: sken uložený bez úprav, nástroj netreba", koniec is None and os.path.exists(out)
       and open(out, "rb").read() == sken, koniec)
    zvolene = []
    aron_img.obrazky.nastroj = lambda: zvolene.append("pillow") or None
    podvrh.data[f"{aron_img.API}/referencedfiles/1"] = b"<html>vypadok</html>"
    out = os.path.join(tmp, "pracovni", "m0d.jpg")
    sys.argv = ["aron_img.py", "00000000-test", "1", "0", out]
    aron_img.main()
    ma("úroveň 0, sken nejde: až potom nástroj (Pillow) a dlaždice; nové spustenie by sken neskúšalo",
       zvolene == ["pillow"] and os.environ.get(aron_img.BEZ_SKENU) == "1" and Image.open(out).size == (700, 500), zvolene)
    aron_img.obrazky.nastroj = povodny_nastroj
    os.environ.pop(aron_img.BEZ_SKENU, None)

    # 5. úroveň 0 bez Pillow a bez ImageMagicku (samostatný proces, import PIL zakázaný)
    ovladac = os.path.join(tmp, "ovladac.py")
    open(ovladac, "w", encoding="utf-8").write(
        "import sys, hashlib\n"
        "class Zakaz:\n"
        "    def find_spec(self, meno, cesta=None, ciel=None):\n"
        "        if meno == 'PIL' or meno.startswith('PIL.'):\n"
        "            raise ImportError('PIL v teste zakázané')\n"
        "sys.meta_path.insert(0, Zakaz())\n"
        f"sys.path.insert(0, {os.path.join(tmp, 'tools')!r})\n"
        "import aron_img, cache\n"
        f"data = open({os.path.join(tmp, 'pracovni', 's0.jpg')!r}, 'rb').read()\n"
        "aron_img.get = lambda url, binary=False, tries=4: data\n"
        f"out = {os.path.join(tmp, 'pracovni', 'bez.jpg')!r}\n"
        "vys = aron_img.fetch_sken('https://x/s', 0, out)\n"
        "print('VYSLEDOK', vys[1] if vys else None, open(out, 'rb').read() == data)\n"
        "print('ODVOD', cache.odvod(out, out + '.2.jpg', None, 2))\n")
    env = dict(os.environ, PATH=os.pathsep.join(p for p in ("/usr/bin", "/bin") if os.path.isdir(p)))
    env.pop("RODOKMEN_OBRAZKY", None)
    r = subprocess.run([sys.executable, "-I", "-X", "utf8", ovladac], capture_output=True, text=True, env=env)
    bez_magick = "magick" not in r.stderr and not shutil.which("magick", path=env["PATH"]) and not shutil.which(
        "convert", path=env["PATH"])
    ma("úroveň 0 bez Pillow aj ImageMagicku: (700, 500), bajty zhodné", "VYSLEDOK (700, 500) True" in r.stdout,
       r.stdout + r.stderr)
    if bez_magick:
        ma("cache.odvod bez Pillow aj ImageMagicku: False (nie výnimka)", "ODVOD False" in r.stdout, r.stdout + r.stderr)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n{sum(VYSLEDKY)} z {len(VYSLEDKY)} v poriadku")
sys.exit(0 if all(VYSLEDKY) else 1)
