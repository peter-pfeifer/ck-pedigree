"""Test webových doplnkov ck-pedigree: vitalne.py, cisty_text.py, viac odpovedí na rodinnú otázku a .htaccess.

Z koreňa repozitára:
  python3 -I tests/web/test_ck_web.py skills/ck-pedigree
  (Windows: python -I -X utf8 …)
Postaví projekt s ukážkovými dátami (novy_projekt.py --ukazka), spustí len export dát (tools/export_web.py,
bez Astra a bez siete) a skontroluje výstupy. Funkcie vitalne() a cisti() skúša priamo.
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile

SKILL = os.path.abspath(sys.argv[1])
sys.path.insert(0, os.path.join(SKILL, "tools"))
from vitalne import vitalne                      # noqa: E402
from cisty_text import cisti, cisti_prepis, nacitaj_mena   # noqa: E402

PY = [sys.executable, "-I", "-X", "utf8"]
VYSLEDKY = []


def ma(nazev, ok, detail=""):
    ok = bool(ok)
    VYSLEDKY.append(ok)
    print(("OK  " if ok else "CHYBA ") + nazev + ("" if ok else f"\n    {str(detail)[-1500:]}"))


# ---------- vitalne ----------
p = {"n": "Jan Novák", "f": ["* 12. 3. 1850 Holice č. 12, syn Josefa Nováka", "kovář v Holicích",
                             "× 4. 5. 1875 Holice Anna Pokorná", "† 1. 2. 1900 Holice (50 let)"]}
top, details = vitalne(p, 8, {8: p})
ma("vitalne: hore narodenie, sobáš a úmrtie", any(x.startswith("* 12. 3. 1850 Holice") for x in top)
   and any(x.startswith("× 4. 5. 1875") for x in top) and any(x.startswith("† 1. 2. 1900 Holice") for x in top), top)
ma("vitalne: ostatné do podrobností", any("kovář" in x for x in details), details)
p2 = dict(p, hore=["* 1850 Holice"])
ma("vitalne: ručná oprava poľom hore=[…]", vitalne(p2, 8, {8: p2})[0] == ["* 1850 Holice"], vitalne(p2, 8, {8: p2})[0])

# ---------- cisty_text ----------
nacitaj_mena({8: {"n": "Jan Novák"}}, [], ["Holice"])
t = cisti("Zapsáno na pokyn uživatele 12. 11. 2026. OPRAVA 5. 5. 2026 (deník #12): Jan NOVÁK (8) byl kovář "
          "v Holicích (čteno mnou 3. 4. 2026); stav prob.")
ma("cisti: bez pracovných stôp", all(x not in t for x in ("#12", "pokyn", "čteno mnou", "OPRAVA", "(8)", "2026")), t)
ma("cisti: VEĽKÉ vlastné meno → Novák, žargón prob → pravděpodobně", "Jan Novák byl kovář" in t and "pravděpodobn" in t, t)
ma("cisti: rok v zátvorke zostane", "(1850)" in cisti("Narodil se v Holicích (1850)."), cisti("Narodil se v Holicích (1850)."))
ma("cisti_prepis: latinčina a čísla nedotknuté", cisti_prepis("Baptizatus est (12) Joannes, filius Josephi") ==
   "Baptizatus est (12) Joannes, filius Josephi")

# ---------- export: viac odpovedí, .htaccess, nové polia ----------
tmp = tempfile.mkdtemp(prefix="ck_web_")
try:
    d = os.path.join(tmp, "p")
    subprocess.run(PY + [os.path.join(SKILL, "tools", "novy_projekt.py"), d, "--ukazka"], capture_output=True, check=True)
    wp = os.path.join(d, "data", "web.json")
    web = json.load(open(wp, encoding="utf-8"))
    web.setdefault("prihlaseni", {}).update(otazka="Jak se jmenoval pes?", odpoved=["Alík", "pes Alik", "ALIK"])
    json.dump(web, open(wp, "w", encoding="utf-8"), ensure_ascii=False)
    r = subprocess.run(PY + [os.path.join(d, "tools", "export_web.py"), "--nasazeni"], capture_output=True, text=True)
    ma("export s viacerými odpoveďami prebehne", r.returncode == 0, r.stdout + r.stderr)
    otisky = [hashlib.sha256(("rodokmen:" + a).encode()).hexdigest() for a in ("alik", "pesalik")]
    ht = open(os.path.join(d, "web", "public", ".htaccess"), encoding="utf-8").read()
    ma(".htaccess: obe odpovede (ALIK = alik bez duplicity)", all(o in ht for o in otisky) and ht.count("|") >= 1
       and "R=401" in ht, ht)
    brana = open(os.path.join(d, "web", "netlify", "edge-functions", "brana.js"), encoding="utf-8").read()
    ma("Netlify brána: HASHES so zoznamom", json.dumps(otisky) in brana, brana[:300])
    nginx = open(os.path.join(d, "web", "nginx.conf"), encoding="utf-8").read()
    ma("nginx: dva riadky otiskov", all(f'"{o}" 1;' in nginx for o in otisky), nginx[:500])
    worker = open(os.path.join(d, "web", "cloudflare", "worker.js"), encoding="utf-8").read()
    ma("Cloudflare brána: HASHES so zoznamom, web nie je otvorený", json.dumps(otisky) in worker
       and "const OTEVRENY = false" in worker, worker[:400])
    sab = os.path.join(d, "web", "cloudflare", "worker.sablona.js")       # starší projekt: šablóna s jednou odpoveďou
    stara = open(sab, encoding="utf-8").read().replace("const HASHES = {{HASHES}};", "const HASH = '{{HASH}}';")
    open(sab, "w", encoding="utf-8").write(stara)
    subprocess.run(PY + [os.path.join(d, "tools", "export_web.py")], capture_output=True, text=True)
    worker = open(os.path.join(d, "web", "cloudflare", "worker.js"), encoding="utf-8").read()
    ma("starší šablóna Cloudflare dostane prvú odpoveď", f"const HASH = '{otisky[0]}';" in worker, worker[:300])
    site = json.load(open(os.path.join(d, "web", "src", "data", "site.json"), encoding="utf-8"))
    osoba = site["people"][site["root"]]
    ma("site.json: osoba má top, summary, details, cz, variants",
       all(k in osoba for k in ("top", "summary", "details", "cz", "variants")), list(osoba)[:30])
    ma("site.json: rod má desc a more", all("more" in l for l in site["lines"].values()))
    web["prihlaseni"]["odpoved"] = ["", "  "]
    json.dump(web, open(wp, "w", encoding="utf-8"), ensure_ascii=False)
    r = subprocess.run(PY + [os.path.join(d, "tools", "export_web.py"), "--nasazeni"], capture_output=True, text=True)
    ma("--nasazeni s prázdnym zoznamom odpovedí → chyba (web by bol otvorený)", r.returncode != 0
       and "není odpověď" in (r.stdout + r.stderr), r.stdout + r.stderr)
    web["prihlaseni"]["odpoved"] = ""
    web["prihlaseni"]["otevreny"] = True
    json.dump(web, open(wp, "w", encoding="utf-8"), ensure_ascii=False)
    r = subprocess.run(PY + [os.path.join(d, "tools", "export_web.py")], capture_output=True, text=True)
    ma("otvorený web: .htaccess sa zmaže", r.returncode == 0 and not os.path.exists(os.path.join(d, "web", "public", ".htaccess")),
       r.stdout + r.stderr)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n{sum(VYSLEDKY)} z {len(VYSLEDKY)} v poriadku")
sys.exit(0 if all(VYSLEDKY) else 1)
