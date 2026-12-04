#!/usr/bin/env python3
"""Zdieľaná medzipamäť obrázkov z archívov – každý obrázok (snímka, dlaždica) sa z archívu stiahne len raz.

Ukladá ju brzda tools/slusne.py: každý obrázok stiahnutý cez brzdu (nástroje, vlastné skripty, pomocníci) sa uloží
podľa adresy a nabudúce sa vezme z disku bez dopytu na archív. Z adresy sa pred uložením odstránia len časti, ktoré
obsah nemenia (;jsessionid=, PHPSESSID, poistky proti medzipamäti typu _=1793… alebo &1793…, utm_…); neznáme
parametre zostávajú – radšej stiahnuť znova, než vrátiť cudziu snímku. Ukladá sa len úspešná odpoveď, ktorá je
naozaj celý obrázok: sedí dĺžka zo servera a súbor má značku konca (prerušené sťahovanie sa neuloží, skrátená
uložená snímka sa zmaže a stiahne znova). Porta fontium a eBadatelna robia výrez a náhľad z uloženej celej
snímky bez siete.

Medzipamäť je spoločná pre všetky projekty na počítači: ~/.cache/rodokmen_snimky/ (Windows
%LOCALAPPDATA%\\rodokmen_snimky), iný priečinok nastaví premenná RODOKMEN_SNIMKY. Najviac 5 GB (RODOKMEN_SNIMKY_GB),
najdlhšie nepoužité súbory sa mažú samy. Celý priečinok sa dá kedykoľvek zmazať, nástroje si obrázky stiahnu znova.

Použitie (z koreňa projektu):
  cache.py stav                       -> koľko miesta zaberá a koľko sťahovaní z archívu ušetrila (podrobne slusne.py stav)
  cache.py uloz <subor.json> [vystup.jpg] [--nahled nahled.jpg]
                                      -> uloží snímku z prehliadača eBadatelny, FamilySearch alebo ZA Opava (výsledok
                                         úryvku v reference/portaly.md); súbor .json potom zmaže
  cache.py najdi <adresa snímky> [--nahled nahled.jpg]
                                      -> cesta k uloženej snímke eBadatelny (/d/… alebo /a/…), FamilySearch
                                         (adresa $dist alebo /ark:/61903/3:1:…) alebo ZA Opava (adresa
                                         showZoomifySeparate…myImageUuid=…), inak kód 1; vypíše aj rozmer
                                         (nájdená snímka sa počíta ako ušetrené otvorenie v prehliadači)
  cache.py z-chromu "<adresa showZoomifySeparate…>" <Z.imagePath> <šírka>x<výška> [vystup.jpg] [--plne]
                                      -> ZA Opava, AHMP: zloží snímku z dlaždíc, ktoré si prehliadač snímok načítal do
                                         medzipamäte Chromu (Edge, Brave), a uloží ju; archív nedostane žiadny dopyt.
                                         Bez --plne polovičné rozlíšenie (na čítanie stačí), s --plne plné
  --nahled nahled.jpg                 -> k tomu rovno náhľad široký 1600 px (na prečítanie stránky, bez siete)

Počíta sa len to, čo by inak naozaj šlo z archívu znova: pri nástrojoch cez brzdu každý obrázok vrátený z disku,
pri eBadatelne nájdenie cez „najdi“ (nie výrezy a náhľady z ebadatelna.py, tie by sa robili z disku aj bez medzipamäte).
"""
import base64, glob, hashlib, json, os, re, shutil, subprocess, sys
from urllib.parse import parse_qsl, urlencode, urlsplit

KOREN = os.environ.get("RODOKMEN_SNIMKY") or os.path.join(
    os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".cache"), "rodokmen_snimky")
LIMIT = float(os.environ.get("RODOKMEN_SNIMKY_GB") or 5) * 1024 ** 3
PRIPONY = ((b"\xff\xd8\xff", ".jpg"), (b"\x89PNG\r\n\x1a\n", ".png"), (b"GIF8", ".gif"), (b"II*\x00", ".tif"),
           (b"MM\x00*", ".tif"), (b"\x00\x00\x00\x0cjP  ", ".jp2"), (b"\xffO\xffQ", ".j2k"))


def cesta(klic):
    """Súbor v medzipamäti; kľúč je relatívna cesta s „/“."""
    return os.path.join(KOREN, *klic.split("/"))


def pripona(data):
    """Prípona podľa prvých bajtov; None = nie je obrázok (chybová stránka, „zablokované“ …)."""
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return next((p for z, p in PRIPONY if data.startswith(z)), None)


def _cely(hlava, konec, velikost):
    """Má obrázok koniec? Prerušené sťahovanie má hlavičku tiež, len mu chýba spodok snímky."""
    p = pripona(hlava)
    if p in (".jpg", ".jp2", ".j2k"):   # značka konce FF D9 (za ní bývá výplň); uvnitř dat se objevit nemůže
        return b"\xff\xd9" in konec
    if p == ".png":
        return b"IEND" in konec[-64:]
    if p == ".gif":
        return konec.rstrip(b"\x00")[-1:] == b";"
    if p == ".webp":
        return int.from_bytes(hlava[4:8], "little") + 8 <= velikost
    return p is not None   # TIFF konec nemá – ohlídá ho jen délka ze serveru


def cely(data, delka=None):
    """Úplný obrázok: sedí dĺžka zo servera (Content-Length), ak je, a má značku konca."""
    if delka is not None and len(data) != delka:
        return False
    return _cely(data[:16], data[-1024:], len(data))


def cely_soubor(path):
    """To isté pre uložený súbor (číta len začiatok a koniec)."""
    try:
        n = os.path.getsize(path)
        with open(path, "rb") as f:
            hlava = f.read(16)
            f.seek(max(0, n - 1024))
            return _cely(hlava, f.read(), n)
    except OSError:
        return False


# --- obrázky podle adresy (ukládá brzda slusne.py) ----------------------------------------------------------------
def klic_url(url):
    """Kľúč podľa adresy bez častí, ktoré obsah nemenia. Neznáme parametre zostávajú."""
    u = urlsplit(url)
    path = re.sub(r";jsessionid=[^/?#;]*", "", u.path, flags=re.I)
    q = []
    for k, v in parse_qsl(u.query, keep_blank_values=True):
        kl = k.lower()
        if kl in ("jsessionid", "phpsessid") or kl.startswith("utm_"):
            continue
        if (kl == "_" and v.isdigit()) or (not v and re.fullmatch(r"\d{10,}", k)):   # pojistka proti mezipaměti
            continue
        q.append((k, v))
    host = (u.hostname or "").lower()
    port = f":{u.port}" if u.port and u.port not in (80, 443) else ""   # http i https = týž obrázek
    norm = f"{host}{port}{path}?{urlencode(sorted(q))}"
    h = hashlib.sha1(norm.encode()).hexdigest()
    return f"web/{host}/{h[:2]}/{h}"


def najdi_url(url):
    """Uložený obrázok pre adresu, alebo None."""
    k = cesta(klic_url(url))
    for _, p in PRIPONY + ((None, ".webp"),):
        if os.path.exists(k + p):
            if not cely_soubor(k + p):   # zkrácený (uložený starší verzí) – smazat a stáhnout znovu
                try:
                    os.remove(k + p)
                except OSError:
                    pass
                return None
            _pouzito(k + p)
            return k + p
    return None


_ulozeno = [0]


def uloz_url(url, data, delka=None):
    """Uloží obrázok stiahnutý z adresy (len skutočný a úplný obrázok). Vracia cestu alebo None."""
    p = pripona(data)
    return uloz(klic_url(url) + p, data) if p and cely(data, delka) else None


# --- společné ---------------------------------------------------------------------------------------------------
def _pouzito(p):
    try:
        os.utime(p)   # naposledy použito – úklid maže nejdéle nepoužité
    except OSError:
        pass


def uklid():
    """Nad limitom zmaže najdlhšie nepoužité súbory (na 90 % limitu)."""
    soubory = []
    for d, _, fs in os.walk(KOREN):
        for f in fs:
            if ".tmp" not in f:
                p = os.path.join(d, f)
                try:
                    st = os.stat(p)
                    soubory.append((st.st_mtime, st.st_size, p))
                except OSError:
                    pass
    celkem = sum(s for _, s, _ in soubory)
    if celkem <= LIMIT:
        return
    for _, s, p in sorted(soubory):
        try:
            os.remove(p)
            celkem -= s
        except OSError:
            continue
        if celkem <= LIMIT * 0.9:
            break


def uloz(klic, data):
    """Atomicky zapíše bajty do medzipamäte (súbežné sťahovanie toho istého obrázka si neprekáža)."""
    p = cesta(klic)
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = f"{p}.{os.getpid()}.{id(data)}.tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, p)
    except OSError:   # plný disk, sandbox bez zápisu – mezipaměť je jen úspora, práci nezastaví
        return None
    _ulozeno[0] += 1
    if _ulozeno[0] % 200 == 1:   # úklid jen občas (prochází celou složku)
        uklid()
    return p


def _magick():
    return (shutil.which("magick") or next(iter(sorted(glob.glob(r"C:\Program Files\ImageMagick*\magick.exe"))), None)
            or (os.name != "nt" and shutil.which("convert")))


def _odvod_pillow(src, out, crop, zmenseni):
    """To isté čo odvod() knižnicou Pillow (počítač bez ImageMagicku); bez Pillow False."""
    try:
        from PIL import Image
    except ImportError:
        return False
    try:
        with Image.open(src) as im:
            im.seek(0)
            im.load()
            icc = im.info.get("icc_profile")
            if crop:
                W, H = im.size
                x0, y0, x1, y1 = crop
                vlevo, nahore = round(x0 * W), round(y0 * H)
                im = im.crop((vlevo, nahore, vlevo + round((x1 - x0) * W), nahore + round((y1 - y0) * H)))
            if zmenseni > 1:
                w, h = im.size   # jako ImageMagick -resize 50 %: zaokrouhlit, ne useknout
                im = im.resize((max(1, int(w / zmenseni + 0.5)), max(1, int(h / zmenseni + 0.5))), Image.LANCZOS)
            if im.mode not in ("RGB", "L"):
                im = im.convert("RGB")
            os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
            im.save(out, "JPEG", quality=90, **({"icc_profile": icc} if icc and im.mode == "RGB" else {}))
        return True
    except (OSError, ValueError):
        return False


def odvod(src, out, crop=None, zmenseni=1):
    """Výrez (zlomky 0–1) a zmenšenie (1, 2, 4 …) z uloženej snímky bez siete. True = podarilo sa.
    ImageMagick, a keď nie je (alebo RODOKMEN_OBRAZKY=pillow), knižnica Pillow – ak je v Pythone, ktorý nástroj spustil."""
    M = None if os.environ.get("RODOKMEN_OBRAZKY", "").strip().lower() == "pillow" else _magick()
    if not M:
        return _odvod_pillow(src, out, crop, zmenseni)
    args = [M, src + "[0]"]
    if crop:
        r = subprocess.run([M, src + "[0]", "-format", "%w %h", "info:"], capture_output=True, text=True)
        try:
            W, H = map(int, r.stdout.split())
        except ValueError:
            return False
        x0, y0, x1, y1 = crop
        args += ["-crop", f"{round((x1 - x0) * W)}x{round((y1 - y0) * H)}+{round(x0 * W)}+{round(y0 * H)}", "+repage"]
    if zmenseni > 1:
        args += ["-resize", f"{100 / zmenseni:g}%"]
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    return subprocess.run(args + ["-quality", "90", out], capture_output=True).returncode == 0


# --- snímky z prohlížeče (eBadatelna, FamilySearch, ZA Opava) -------------------------------------------------------------------------------
EBAD = re.compile(r"ebadatelna\.soapraha\.cz/(d|a)/(\d+)/(\d+)")


EBAD_WEB = "ebadatelna.soapraha.cz"


def _slusne():
    """Brzda tools/slusne.py z rovnakého priečinka (python -I nepridáva priečinok skriptu do cesty)."""
    d = os.path.dirname(os.path.abspath(__file__))
    if d not in sys.path:
        sys.path.insert(0, d)
    import slusne
    return slusne


def _zapocti(host, velikost, z_disku=True):
    """Štatistika pre slusne.py stav (stiahnuté z archívu / vzaté z disku). Bez brzdy sa nič nepočíta."""
    try:
        slusne = _slusne()
        slusne.zapocti(host, velikost, z_disku)
    except Exception:   # noqa: BLE001 – statistika nesmí zastavit práci
        pass


def klic_ebadatelna(druh, xid, n):
    return f"ebadatelna/{druh}/{xid}/sn{int(n):04d}.jpg"


# FamilySearch: snímek určuje ARK „3:1:XXXX-XXXX-XXX“ – stejný v adrese $dist i v trvalém odkazu /ark:/61903/3:1:…
FS = re.compile(r"familysearch\.org/.*?\b3:1:([0-9A-Z]{4}-[0-9A-Z-]{4,})")
FS_WEB = "www.familysearch.org"

# ZA Opava: snímek určuje myImageUuid v adrese prohlížeče snímků (showZoomifySeparate), dá se zjistit bez otevření snímku
ZAO = re.compile(r"archives\.cz/da/showZoomifySeparate\?.*?\bmyImageUuid=([0-9A-Fa-f-]{32,36})")
ZAO_WEB = "images.archives.cz"
# AHMP (nový Archivní katalog digi.ahmp.cz od 30. 11. 2026): stejný software jako ZA Opava
AHMP = re.compile(r"digi\.ahmp\.cz/pragapublica/showZoomifySeparate\?.*?\bmyImageUuid=([0-9A-Fa-f-]{32,36})")
AHMP_WEB = "digi-images.ahmp.cz"


def z_prohlizece(adresa):
    """(kľúč v medzipamäti, web) pre adresu snímky z prehliadača (eBadatelna, FamilySearch), inak None."""
    m = EBAD.search(adresa or "")
    if m:
        return klic_ebadatelna(*m.groups()), EBAD_WEB
    m = FS.search(adresa or "")
    if m:
        return f"familysearch/3_1_{m.group(1)}.jpg", FS_WEB   # bez dvojteček – Windows je v názvu souboru neumí
    m = ZAO.search(adresa or "")
    if m:
        return f"zaopava/{m.group(1).replace('-', '').lower()}.jpg", ZAO_WEB
    m = AHMP.search(adresa or "")
    if m:
        return f"ahmp/{m.group(1).replace('-', '').lower()}.jpg", AHMP_WEB
    return None


def _sirka(p):
    """Šírka a výška uloženej snímky (ImageMagick), inak None."""
    M = _magick()
    r = subprocess.run([M, p + "[0]", "-format", "%w %h", "info:"], capture_output=True, text=True) if M else None
    return tuple(map(int, r.stdout.split())) if r and re.fullmatch(r"\d+ \d+", r.stdout.strip()) else None


# --- ZA Opava a AHMP: dlaždice z mezipaměti prohlížeče ---------------------------------------------------------------
# Archivy posílají dlaždice s „Cache-Control: … public“ (ZA Opava 10 hodin, AHMP 1 hodinu), Chrome je drží na disku. Čteme jen
# soubory na disku – žádný dotaz na archiv. Chrome má dva formáty mezipaměti: „simple“ (soubory <hash>_0; macOS,
# Linux) a „blockfile“ (index, data_0–3, f_XXXXXX; Windows).
TILE = re.compile(r"(/ximage/\S+?\.jpg)/TileGroup\d+/(\d+)-(\d+)-(\d+)\.jpg$", re.I)


def _slozky_prohlizece():
    """Priečinky Cache_Data všetkých profilov Chromu, Edge, Brave a Chromia."""
    home = os.path.expanduser("~")
    lad = os.environ.get("LOCALAPPDATA") or ""
    zaklady = [os.path.join(home, "Library", "Caches", *p) for p in
               (("Google", "Chrome"), ("Microsoft Edge",), ("BraveSoftware", "Brave-Browser"), ("Chromium",))]
    zaklady += [os.path.join(home, ".cache", p) for p in
                ("google-chrome", "microsoft-edge", "BraveSoftware/Brave-Browser", "chromium")]
    zaklady += [os.path.join(lad, *p, "User Data") for p in
                (("Google", "Chrome"), ("Microsoft", "Edge"), ("BraveSoftware", "Brave-Browser"), ("Chromium",))] if lad else []
    return [d for z in zaklady for d in glob.glob(os.path.join(z, "*", "Cache", "Cache_Data"))]


def _simple(slozka, hledej):
    eof = (0xf4fa6f45970d41d8).to_bytes(8, "little")
    for f in glob.glob(os.path.join(slozka, "*_0")):
        try:
            b = open(f, "rb").read()
        except OSError:
            continue
        if len(b) < 24 or b[:8] != (0xfcfb6d1ba7725c30).to_bytes(8, "little"):
            continue
        n = int.from_bytes(b[12:16], "little")
        klic = b[24:24 + n].decode("utf-8", "replace")
        if hledej in klic:
            konec = b.find(eof, 24 + n)
            yield klic, b[24 + n:konec if konec > 0 else None]


def _blockfile(slozka, hledej):
    """Formát blockfile (net/disk_cache/blockfile/disk_format.h): záznamy po 256 B v data_1, kľúč v zázname,
    telo odpovede (prúd 1) v data_N alebo v samostatnom f_XXXXXX."""
    soubory = {}

    def blok(adresa, velikost):
        if not adresa >> 31:
            return None
        typ = (adresa >> 28) & 7
        if typ == 0:   # samostatný soubor f_XXXXXX
            try:
                return open(os.path.join(slozka, f"f_{adresa & 0x0FFFFFFF:06x}"), "rb").read(velikost)
            except OSError:
                return None
        bs = {1: 36, 2: 256, 3: 1024, 4: 4096}.get(typ)
        if not bs:
            return None
        n = (adresa >> 16) & 0xFF
        if n not in soubory:
            try:
                soubory[n] = open(os.path.join(slozka, f"data_{n}"), "rb").read()
            except OSError:
                return None
        start = 8192 + (adresa & 0xFFFF) * bs
        return soubory[n][start:start + velikost]

    try:
        d1 = open(os.path.join(slozka, "data_1"), "rb").read()
    except OSError:
        return
    for o in range(8192, len(d1) - 256, 256):
        n = int.from_bytes(d1[o + 32:o + 36], "little")
        if not 0 < n <= 928:   # klíč přímo v záznamu (až 4 bloky)
            continue
        klic = d1[o + 96:o + 96 + n].decode("utf-8", "replace")
        if hledej not in klic:
            continue
        velikost = int.from_bytes(d1[o + 44:o + 48], "little")
        adresa = int.from_bytes(d1[o + 60:o + 64], "little")
        data = blok(adresa, velikost) if 0 < velikost < 2 ** 24 else None
        if data:
            yield klic, data


def dlazdice_z_prohlizece(cesta_obrazku):
    """{(úroveň, x, y): bajty} pre snímku podľa Z.imagePath zo všetkých medzipamätí prehliadačov; (dlaždice, formáty)."""
    hledej = urlsplit(cesta_obrazku).path if "://" in cesta_obrazku else cesta_obrazku
    t, formaty = {}, set()
    for slozka in _slozky_prohlizece():
        if os.path.exists(os.path.join(slozka, "data_1")):
            formaty.add("blockfile")
            zdroj = _blockfile(slozka, hledej)
        else:
            formaty.add("simple")
            zdroj = _simple(slozka, hledej)
        for klic, data in zdroj:
            m = TILE.search(klic)
            if m and data[:2] == b"\xff\xd8" and cely(data):
                t[tuple(map(int, m.group(2, 3, 4)))] = data
    return t, formaty


def urovne(W, H, T=256):
    """Rozmery úrovní Zoomify od najmenšej (0) po plné rozlíšenie."""
    d = []
    while True:
        d.insert(0, (W, H))
        if W <= T and H <= T:
            return d
        W, H = (W + 1) // 2, (H + 1) // 2


def sloz_z_prohlizece(cesta_obrazku, W, H, out, plne=False):
    """Zloží snímku z dlaždíc v medzipamäti prehliadača. Vracia (w, h, chýbajúce [(x, y)], formáty)."""
    t, formaty = dlazdice_z_prohlizece(cesta_obrazku)
    d = urovne(W, H)
    L = len(d) - 1 if plne else len(d) - 2
    w, h = d[L]
    nx, ny = -(-w // 256), -(-h // 256)
    chybi = [(x, y) for y in range(ny) for x in range(nx) if (L, x, y) not in t]
    if chybi:
        return w, h, chybi, formaty
    M = _magick()
    if not M:
        sys.exit("chýba ImageMagick (magick) – bez neho snímku nezložím")
    import tempfile
    tmp = tempfile.mkdtemp(prefix="rodokmen_dlazdice_")
    try:
        args = [M, "-size", f"{w}x{h}", "xc:white"]
        for (l, x, y), data in t.items():
            if l == L:
                f = os.path.join(tmp, f"{x}-{y}.jpg")
                open(f, "wb").write(data)
                args += [f, "-geometry", f"+{x * 256}+{y * 256}", "-composite"]
        if subprocess.run(args + ["-quality", "92", out], capture_output=True).returncode:
            sys.exit("ImageMagick snímku nezložil")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return w, h, [], formaty


def _ze_souboru(path):
    d = json.loads(open(path, encoding="utf-8").read())
    if isinstance(d, str):   # Playwright ukládá výsledek jako řetězec JSON
        d = json.loads(d)
    return d


NAHLED_PX = 1600


def _pocet(n, jeden, dva, vela):
    """„1 súbor“, „3 súbory“, „5 súborov“ – slovenský tvar podľa počtu (1 / 2–4 / 5+)."""
    return f"{n} " + (jeden if n == 1 else dva if 2 <= n <= 4 else vela)


def _nahled(src, out, sirka=None):
    """Náhľad široký NAHLED_PX (menšia snímka sa len skopíruje)."""
    if not out:
        return
    if not sirka:
        M = _magick()
        r = subprocess.run([M, src + "[0]", "-format", "%w", "info:"], capture_output=True, text=True) if M else None
        sirka = int(r.stdout) if r and r.stdout.strip().isdigit() else NAHLED_PX
    if odvod(src, out, zmenseni=max(1, int(sirka) / NAHLED_PX)):
        print("náhľad:", out)
    else:
        print("náhľad sa nepodaril (chýba ImageMagick?) – snímka je uložená, náhľad urob cez ebadatelna.py snimek … nahled")


def main(a):
    for s in (sys.stdout, sys.stderr):   # UTF-8 výstup i na Windows bez -X utf8
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    if not a or a[0] in ("-h", "--help"):
        sys.exit(__doc__)
    nahled = None
    if "--nahled" in a:
        i = a.index("--nahled")
        if i + 1 >= len(a):
            sys.exit("--nahled potrebuje súbor, napr. --nahled pracovni/nahled.jpg")
        nahled = a[i + 1]
        a = a[:i] + a[i + 2:]
    if a[0] == "stav":
        n = s = 0
        for d, _, fs in os.walk(KOREN):
            for f in fs:
                n += 1
                s += os.path.getsize(os.path.join(d, f))
        print(f"{KOREN}: {_pocet(n, 'súbor', 'súbory', 'súborov')}, {s / 1024 ** 2:.0f} MB z {LIMIT / 1024 ** 3:g} GB "
              "(najdlhšie nepoužité sa nad limitom mažú samy)")
        try:
            slusne = _slusne()
            slusne._stav_mezipameti(slusne._slozka())
        except Exception:   # noqa: BLE001
            pass
    elif a[0] == "uloz" and len(a) > 1:
        d = _ze_souboru(a[1])
        zdroj = z_prohlizece(d.get("adresa", ""))
        if d.get("chybi"):
            sys.exit(f"chýbajúce dlaždice: {d['chybi']} – prehliadač ich nenačítal; spusti úryvok pre dlaždice znova "
                     "(doplní len chýbajúce) a potom skladanie")
        if not zdroj or not str(d.get("data", "")).startswith("data:image/"):
            sys.exit("súbor nie je výsledok úryvku pre eBadatelnu, FamilySearch ani ZA Opava (chýba adresa snímky "
                     "alebo obrázok)")
        klic, web = zdroj
        znovu = os.path.exists(cesta(klic))   # snímek už byl uložený – prohlížeč ho načetl z archivu zbytečně
        data = base64.b64decode(d["data"].split(",", 1)[1])
        if not cely(data):
            sys.exit("snímka z prehliadača nie je celá (chýba koniec obrázka) – počkaj na načítanie a ulož ju znova")
        stary = _sirka(cesta(klic)) if znovu and web in (ZAO_WEB, AHMP_WEB) else None
        if stary and d.get("w") and stary[0] > int(d["w"]):   # ZA Opava: menší rozlišení nepřepíše větší
            print(f"v medzipamäti už je väčšia snímka ({stary[0]} × {stary[1]}) – nechávam ju:", cesta(klic))
            os.remove(a[1])
            _nahled(cesta(klic), nahled, stary[0])
            return
        p = uloz(klic, data)
        _zapocti(web, len(data), z_disku=False)
        if not p:
            sys.exit(f"do {KOREN} nejde zapisovať")
        os.remove(a[1])
        print("uložené:", p, f"({d.get('w')} × {d.get('h')})")
        if znovu:
            print("pozor: táto snímka už v medzipamäti bola – nabudúce sa najprv opýtaj „cache.py najdi <adresa>“")
        if len(a) > 2:
            os.makedirs(os.path.dirname(os.path.abspath(a[2])), exist_ok=True)
            shutil.copyfile(p, a[2])
            print(a[2])
        _nahled(p, nahled, d.get("w"))
    elif a[0] == "z-chromu" and len(a) > 3:
        plne = "--plne" in a
        a = [x for x in a if x != "--plne"]
        zdroj = z_prohlizece(a[1])
        rozmer = re.fullmatch(r"(\d+)[x×](\d+)", a[3])
        if not zdroj or zdroj[1] not in (ZAO_WEB, AHMP_WEB) or not rozmer:
            sys.exit('použitie: cache.py z-chromu "<adresa showZoomifySeparate…myImageUuid=…>" <Z.imagePath> '
                     "<Z.imageW>x<Z.imageH> [vystup.jpg] [--plne] [--nahled nahled.jpg]")
        if not _slozky_prohlizece():
            sys.exit("nenašiel som medzipamäť Chromu, Edge ani Brave – snímku čítaj zo snímok obrazovky (portaly.md)")
        W, H = map(int, rozmer.groups())
        klic = zdroj[0]
        stary = _sirka(cesta(klic)) if os.path.exists(cesta(klic)) else None
        cil = cesta(klic) + f".{os.getpid()}.tmp.jpg"
        os.makedirs(os.path.dirname(cil), exist_ok=True)
        w, h, chybi, formaty = sloz_z_prohlizece(a[2], W, H, cil, plne)
        if chybi:
            z = 1 if plne else 0.5
            radky = sorted({y for _, y in chybi})
            sys.exit(f"v medzipamäti prehliadača {'chýbajú' if 2 <= len(chybi) <= 4 else 'chýba'} "
                     f"{_pocet(len(chybi), 'dlaždica', 'dlaždice', 'dlaždíc')} (riadky "
                     f"{radky[0]}–{radky[-1]} z {-(-h // 256)}; formát {', '.join(sorted(formaty))}). Prehliadač snímok "
                     f"ich nenačítal: prejdi stránku po pohľadoch (Z.Viewport.zoomAndPanToView(x, y, {z}), pauza 2,5 s) "
                     "a spusti znova. Keď nepribudnú ani potom, medzipamäť prehliadača sa nedá čítať – čítaj zo snímok "
                     "obrazovky.")
        if stary and stary[0] > w:
            os.remove(cil)
            print(f"v medzipamäti už je väčšia snímka ({stary[0]} × {stary[1]}) – nechávam ju:", cesta(klic))
            p = cesta(klic)
        else:
            os.replace(cil, cesta(klic))
            p = cesta(klic)
            print("uložené:", p, f"({w} × {h})")
        _pouzito(p)
        if len(a) > 4:
            os.makedirs(os.path.dirname(os.path.abspath(a[4])), exist_ok=True)
            shutil.copyfile(p, a[4])
            print(a[4])
        _nahled(p, nahled, w)
    elif a[0] == "najdi" and len(a) > 1:
        zdroj = z_prohlizece(a[1])
        p = cesta(zdroj[0]) if zdroj else None
        if not p or not os.path.exists(p):
            sys.exit(1)
        if not cely_soubor(p):   # zkrácený – smazat, snímek se uloží znovu z prohlížeče
            os.remove(p)
            sys.exit(1)
        _pouzito(p)
        _zapocti(zdroj[1], os.path.getsize(p))   # snímek se nemusí znovu otevírat v prohlížeči
        r = _sirka(p)
        print(p, f"({r[0]} × {r[1]})" if r else "")
        _nahled(p, nahled)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
