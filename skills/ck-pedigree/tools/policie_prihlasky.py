#!/usr/bin/env python3
"""Pražské policajné prihlášky 1850–1914 (Národní archiv, digi.nacr.cz/prihlasky2) bez prehliadača.

Použitie (z koreňa projektu):
  policie_prihlasky.py <Priezvisko> [Meno] [rok_od] [rok_do]  -> poradie | priezvisko | meno | rok narodenia
Priezvisko je začiatok mena bez diakritiky („Kolar“ nájde Kolář, Kolár, Kolarik…). Roky = rok narodenia osoby.
Web vráti bez prehliadača len prvých 20 výsledkov – keď je ich viac, zúž hľadanie menom alebo rokmi.
  policie_prihlasky.py karta <poradie> <výstup.jpg> <Priezvisko> [Meno] [rok_od] [rok_do]
      -> stiahne kartu (hlava rodiny, manželka s miestom narodenia, deti, adresy) z výsledku rovnakého hľadania (aj poradie nad 20)
         a vypíše citáciu a trvalý odkaz (portál dáva kartu len v 1000 × 1333 px). Nástroj overí, že je na karte
         vyznačená hľadaná osoba – pri priškrtení portál vie vrátiť cudziu kartu; potom skončí chybou a nič neukladá.
Portál priškrcuje podľa IP: karty sťahuj po jednej (brzda: 1 dopyt za 4 s).
Trvalý odkaz na kartu:
  https://digi.nacr.cz/prihlasky2/index.php?action=link&ref=czarch:CZ-100000010:874&karton=<K>&folium=<F>
Pokrýva Prahu I–VIII. Smíchov, Vinohrady, Žižkov, Karlín a pod. boli do 1922 samostatné mestá – tam prihlášky nie sú.
"""
import html, re, sys, time, unicodedata, urllib.parse, urllib.request
if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):   # nápověda místo pádu
    sys.exit(__doc__.strip())
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import slusne  # noqa: E402 – brzda proti zablokování archivem (společný limit dotazů, tools/slusne.py)
for _s in (sys.stdout, sys.stderr):   # UTF-8 výstup i na Windows bez -X utf8 (cp1250 neumí třeba „→“)
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

BASE = "https://digi.nacr.cz/prihlasky2/"
_op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor())
_op.addheaders = [("User-Agent", "Mozilla/5.0 (rodokmen)")]


def get(url, data=None):
    if data:
        data = urllib.parse.urlencode(data).encode()
    for i in range(5):   # server občas neodpovídá
        try:
            return _op.open(url, data, timeout=40).read().decode("utf-8", "replace")
        except Exception as e:
            print("znova", i + 1, e, file=sys.stderr)
            time.sleep(5 * (i + 1))
    sys.exit("server neodpovedá")


def _pocet(n, jeden, dva, vela):
    """„1 záznam“, „3 záznamy“, „5 záznamov“ – slovenský tvar podľa počtu (1 / 2–4 / 5+)."""
    return f"{n} " + (jeden if n == 1 else dva if 2 <= n <= 4 else vela)


def holy(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)).lower()


def over_kartu(h, poradi, prijmeni, jmeno, od, do, radek):
    """Portál pri priškrtení vie vrátiť kartu z iného hľadania (B-712): over poradie a hľadanú osobu na karte."""
    lide = [html.unescape(re.sub(r"<[^>]+>", "", x)).strip() for x in re.findall(r"<div>(.*?)</div>",
            (re.search(r'<div class="seznam_lidi">(.*?</div>)</div>', h, re.S) or re.search("()", "")).group(1))]
    osoba = re.search(r'<div class="seznam_lidi">.*?<strong>(.*?)</strong>', h, re.S)
    osoba = html.unescape(re.sub(r"<[^>]+>", "", osoba.group(1))).strip() if osoba else ""
    c = re.search(r"záznam č\.\s*(\d+)", h)
    chyby = []
    if not c or c.group(1) != str(poradi):
        chyby.append(f"portál ukazuje záznam č. {c.group(1) if c else '?'}, nie {poradi}")
    slova, rok = re.findall(r"[^\s()]+", holy(osoba)), re.search(r"\((\d{4})\)\s*$", osoba)
    if not osoba:
        chyby.append("na karte nie je vyznačená hľadaná osoba")
    else:
        if not any(w.startswith(holy(prijmeni)) for w in slova):
            chyby.append(f"vyznačená osoba „{osoba}“ nemá priezvisko „{prijmeni}…“")
        if jmeno and not any(w.startswith(holy(jmeno)) for w in slova):
            chyby.append(f"vyznačená osoba „{osoba}“ nemá meno „{jmeno}…“")
        if rok and ((od and int(rok.group(1)) < int(od)) or (do and int(rok.group(1)) > int(do))):
            chyby.append(f"rok narodenia {rok.group(1)} je mimo {od}–{do}")
        if radek and (holy(radek[1]) not in holy(osoba) or radek[3] and radek[3] not in osoba
                      or radek[2].strip() and holy(radek[2].strip()) not in slova):
            chyby.append(f"vo výsledkoch je pod č. {poradi} „{radek[1]} {radek[2]} ({radek[3]})“, na karte „{osoba}“")
    if chyby:
        sys.exit("Karta NEZODPOVEDÁ hľadaniu – portál pravdepodobne priškrcuje a vrátil cudziu kartu. Nič nezapisuj, skús to "
                 "neskôr znova (celé hľadanie).\n  " + "\n  ".join(chyby) + (f"\n  na karte: {', '.join(lide)}" if lide else ""))
    return lide


def karta(session, poradi, out, overeni):
    h = get(f"{BASE}?session={session}&action=image&record={poradi}")
    m = re.search(r'src="images/((\d+)-(\d+)\.jpg)"', h, re.I)   # i .JPG
    if not m:
        sys.exit(f"karta č. {poradi} sa nenašla (je poradie z tohto hľadania?)")
    lide = over_kartu(h, poradi, *overeni)
    for i in range(5):
        try:
            data = _op.open(BASE + "images/" + m.group(1), timeout=60).read()
            break
        except Exception as e:
            print("znova", i + 1, e, file=sys.stderr)
            time.sleep(5 * (i + 1))
    else:
        sys.exit("server neodpovedá")
    if not data.startswith(b"\xff\xd8"):   # při přiškrcení místo obrázku stránka s chybou
        sys.exit("portál nevrátil obrázok karty (priškrcuje?) – skús to neskôr, nič sa neuložilo")
    with open(out, "wb") as f:
        f.write(data)
    k, fo = int(m.group(2)), int(m.group(3))
    print(out, f"– Národní archiv, Policejní ředitelství I, konskripce, kartón {k}, obraz {fo}")
    print("na karte:", ", ".join(lide), "(vyznačená = hľadaná osoba; napriek tomu over čítaním)")
    print(f"odkaz: {BASE}index.php?action=link&ref=czarch:CZ-100000010:874&karton={k}&folium={fo}")


RX = re.compile(r'record=(\d+)">([^<]*)</a></td>\s*<td class="table_jmeno">([^<]*)</td>\s*<td class="table_rok">([^<]*)<')


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    args = sys.argv[1:]
    card = None
    if args[0] == "karta":
        if len(args) < 4 or not args[1].isdigit():
            sys.exit(__doc__)
        card, args = (args[1], args[2]), args[3:]
    a = args + ["", "", ""]
    prijmeni, jmeno, od, do = a[0], a[1], a[2], a[3]
    m = re.search(r"session=([0-9a-f]+)", get(BASE))
    if not m:
        sys.exit("nepodarilo sa otvoriť vyhľadávanie (zmenil sa web?)")
    h = get(BASE + "?session=" + m.group(1),
            {"prijmeni": prijmeni, "jmeno": jmeno, "action": "hledani2", "odroku": od, "doroku": do})
    if card:
        radky = {r[0]: r for r in RX.findall(h)}
        return karta(m.group(1), *card, (prijmeni, jmeno, od, do, radky.get(card[0])))
    m = re.search(r"záznamů:\s*(\d+)", h)
    n = int(m.group(1)) if m else 0
    print(f"# {prijmeni} {jmeno} {od}–{do}: {_pocet(n, 'záznam', 'záznamy', 'záznamov')}")
    for r in RX.findall(h):
        print("\t".join(x.strip() for x in r))
    if n > 20:
        print(f"# zobrazených len 20 z {n} – zúž hľadanie menom alebo rokmi narodenia")


if __name__ == "__main__":
    main()
