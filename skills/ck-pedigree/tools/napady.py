#!/usr/bin/env python3
"""Námety na zaujímavosti: prejde data/osoby.py a vypíše veci, z ktorých bývajú pekné „fun facts“.

Použitie (z koreňa projektu): python3 -I tools/napady.py [priečinok projektu]

Hľadá: svadby krátko pred pôrodom (a „presné trafy“ deväť mesiacov po svadbe), deti narodené pred svadbou,
veľký vekový rozdiel manželov, sobáše veľmi mladých a starých, viacnásobné sobáše, dlhovekosť, úmrtie matky
krátko po pôrode, úmrtia v rokoch epidémií a vojen, rod v jednom dome po generácie, predkov v rodokmeni viackrát,
najstarších predkov, remeslá v rodoch, narodenie na Vianoce.

Sú to len NÁMETY z dát – každý over v zápise (dáta bývajú neisté) a až potom napíš do data/zajimavosti.md
ako krátky príbeh (pozri reference/pribehy.md).
"""
import datetime, os, re, sys
if sys.argv[1:2] in (["-h"], ["--help"]):   # nápověda místo pádu
    sys.exit(__doc__.strip())
from collections import defaultdict
for _s in (sys.stdout, sys.stderr):   # UTF-8 výstup i na Windows bez -X utf8 (cp1250 neumí třeba „→“)
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATE = r"(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})"
EPIDEMIE = {1771: "hladomor", 1772: "hladomor a týfus", 1805: "týfus", 1831: "cholera", 1832: "cholera", 1836: "cholera",
            1849: "cholera", 1850: "cholera", 1855: "cholera", 1866: "cholera a prusko-rakúska vojna",
            1873: "cholera", 1918: "španielska chrípka", 1919: "španielska chrípka"}


def load():
    ns = {}
    exec(open(os.path.join(ROOT, "data", "osoby.py"), encoding="utf-8-sig").read(), ns)
    return ns["P"], ns.get("LINES", {}), ns.get("SAME", {})


NEPRESNE = re.compile(r"^\S\s*(?:\S+\s+)?(?:před|po|mezi|asi|kolem|okolo|cca|nejpozději|nejdříve"
                      r"|pred|medzi|najneskôr|najskôr|najneskor|najskor)\b", re.I)   # česky aj slovensky


def event(p, sym):
    """Všetky dátumy udalosti (* × †) z faktov osoby; „† pred 6/1919“, „asi 1850“ a pod. nie sú presný dátum."""
    out = []
    for f in p.get("f", []):
        if f.strip().startswith(sym) and not NEPRESNE.match(f.strip()):
            m = re.search(DATE, re.sub(r"\([^)]*\)", "", f))   # ne datum zdroje v závorce („(zdroj, 17. 11. 2026)“)
            if m:
                try:
                    out.append((datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1))), f))
                except ValueError:
                    pass
    return out


def year_of(p, sym):
    for f in p.get("f", []):
        if f.strip().startswith(sym) and not NEPRESNE.match(f.strip()):
            m = re.search(r"\d{4}", f)
            if m:
                return int(m.group())
    return None


def pocet(n, jeden, dva, pat):
    """Číslo so slovenským tvarom podstatného mena: 1 / 2–4 / 0 a 5+ (pocet(3, "deň", "dni", "dní"))."""
    return f"{n} {jeden if n == 1 else dva if 2 <= n <= 4 else pat}"


def line_of(k):
    while k > 15:
        k //= 2
    return k if k >= 8 else None


def main():
    P, LINES, SAME = load()
    real = {k: p for k, p in P.items() if k not in SAME}
    name = lambda k: f"{P[k]['n']} ({k})"
    ideas = defaultdict(list)

    for k, p in real.items():
        births, marr, deaths = event(p, "*"), event(p, "×"), event(p, "†")
        b = births[0][0] if births else None
        # svatba × narození dítěte v přímé linii (dítě předka k je k // 2)
        if k >= 2 and k % 2 == 0 and marr and (k // 2) in P:
            cb = event(P[k // 2], "*")
            wife = P.get(k + 1, {}).get("n", "").split()
            mine = [m for m in marr if wife and wife[-1][:5] in m[1]] or (marr if len(marr) == 1 else [])
            if cb:
                for md, _ in mine:
                    days = (cb[0][0] - md).days
                    if -3650 < days < 0:
                        ideas["Dieťa narodené pred svadbou"].append(f"{name(k // 2)} sa narodil(a) {pocet(-days, 'deň', 'dni', 'dní')} PRED svadbou rodičov {name(k)} a {name(k + 1)} – legitimácia?")
                    elif 0 <= days < 245:
                        ideas["Svadba na poslednú chvíľu"].append(f"{name(k // 2)} sa narodil(a) {pocet(days, 'deň', 'dni', 'dní')} po svadbe rodičov {name(k)} × {name(k + 1)}")
                    elif 255 <= days <= 280:
                        ideas["Presná trefa (≈ 9 mesiacov po svadbe)"].append(f"{name(k // 2)} sa narodil(a) {days} dní po svadbe rodičov")
        # věk při sňatku, věkový rozdíl manželů
        if b and marr:
            for md, f in marr:
                age = (md - b).days / 365.25
                if age < 19:
                    ideas["Veľmi mladý sobáš"].append(f"{name(k)} sa vydávala/ženil vo veku {age:.0f} rokov ({f})")
                elif age > 45:
                    ideas["Sobáš v zrelom veku"].append(f"{name(k)} sa ženil/vydávala vo veku {age:.0f} rokov ({f})")
        if k % 2 == 0 and (k + 1) in real and b:
            wb = event(real[k + 1], "*")
            if wb:
                diff = (wb[0][0] - b).days / 365.25
                if abs(diff) >= 12:
                    older = name(k) if diff > 0 else name(k + 1)
                    ideas["Veľký vekový rozdiel manželov"].append(f"{name(k)} × {name(k + 1)}: rozdiel {abs(diff):.0f} rokov (starší {older})")
        n = p.get("note", "")
        n = n if isinstance(n, str) else " ".join(h + ": " + (" ".join(x) if isinstance(x, (list, tuple)) else x) for h, x in n)
        txt = " | ".join(p.get("f", []) + [n])
        m = re.search(r"[^|]{0,60}\b(vdov|podruhé|potřetí|ovdov|druhýkrát|tretíkrát|po druhý raz|po tretí raz)[^|]{0,80}",
                      txt, re.I)   # česky aj slovensky
        if len([f for f in p.get("f", []) if f.strip().startswith("×")]) >= 2 or m:
            ideas["Viac sobášov / vdovstvo"].append(f"{name(k)}: " + ("; ".join(f for f in p.get("f", []) if f.strip().startswith("×")) if not m else m.group(0).strip())[:200])
        # dlouhověkost, úmrtí po porodu, epidemie
        if b and deaths:
            age = (deaths[0][0] - b).days / 365.25
            if age >= 85:
                ideas["Dlhovekosť"].append(f"{name(k)} sa dožil(a) {age:.0f} rokov")
        if k % 2 == 1 and k >= 3 and deaths and (k // 2) in P:
            cb = event(P[k // 2], "*")
            if cb and 0 <= (deaths[0][0] - cb[0][0]).days <= 60:
                ideas["Matka zomrela krátko po pôrode"].append(f"{name(k)} zomrela {pocet((deaths[0][0] - cb[0][0]).days, 'deň', 'dni', 'dní')} po narodení {name(k // 2)}")
        dy = year_of(p, "†")
        if dy in EPIDEMIE:
            ideas["Úmrtie v roku epidémie / vojny"].append(f"{name(k)} † {dy} – {EPIDEMIE[dy]}? (over príčinu v zápise)")
        if b and b.month == 12 and b.day in (24, 25):
            ideas["Narodenie na Vianoce"].append(f"{name(k)} * {b.day}. 12. {b.year}")

    # rod v jednom domě: stejná obec a číslo popisné přes generace v otcovské linii
    shown = {}
    for k in sorted(real):
        if k % 2 == 1 or (k // 2 in real and k // 2 >= 2 and (k // 2) % 2 == 0):
            continue   # začni od nejmladšího muže řetězce
        chain, kk = [], k
        while kk in real:
            houses = re.findall(r"([A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽĽĹŔÔÄ][\wáčďéěíňóřšťúůýž]+(?: [\wáčďéěíňóřšťúůýž]+)?) (?:čp\.|č\.|No\.?|N\.)\s*(\d+)", " ".join(real[kk].get("f", [])))
            keys = {}
            for o, n in houses:
                keys.setdefault(" ".join(w[:4] for w in o.split()) + f" {n}", f"{o} čp. {n}")   # kmen obce kvůli skloňování
            shown.update({kk2: v for kk2, v in keys.items() if kk2 not in shown})
            chain.append((kk, set(keys)))
            kk *= 2
        for i in range(len(chain)):
            for h in chain[i][1]:
                run = [c[0] for c in chain[i:] if h in c[1]]
                j = i
                while j < len(chain) and h in chain[j][1]:
                    j += 1
                if j - i >= 3 and (i == 0 or h not in chain[i - 1][1]):
                    ideas["Rod v jednom dome"].append(f"{shown[h]}: {j - i} {'generácie' if j - i < 5 else 'generácií'} ({', '.join(name(c) for c in run[: j - i])})")

    for alias, main_k in SAME.items():
        ideas["Predok v rodokmeni viackrát (sobáš príbuzných)"].append(f"{name(main_k)} je zároveň predkom č. {alias}")
    oldest = sorted((y, k) for k, p in real.items() if p.get("st") == "doc" for y in [year_of(p, "*") or year_of(p, "×")] if y)[:3]
    for y, k in oldest:
        ideas["Najstarší doložení predkovia"].append(f"{name(k)} – {y}")
    trades = defaultdict(set)
    for k, p in real.items():
        for f in p.get("f", []):
            if re.match(r"\s*[*×†]", f) or re.search(r"\d{4}", f):
                continue
            for t in re.split(r"[;,(]", f):
                t = re.sub(r"\s+(v|ve|vo|na|z|ze|zo|u|pri)\s.*$", "", t.strip())
                if t and t[0].islower() and not re.match(r"(dcera|syn|z|ze|provd|později|rodem|nemanž|vdova|obyvatel"
                                                         r"|dcéra|zo|vydat\w*|neskôr|rodom|obyvateľ\w*)\b", t) and len(t) < 30 \
                        and not re.search(r"\)|^a |čp|panství|fara|strom|čten|zjištěn|narození|děti|pověsti|nečiteln"
                                          r"|panstv|čítan|zisten|narodeni|deti|povest|nečitateľn", t):
                    trades[LINES.get(line_of(k), ("?",))[0] if line_of(k) else "východisková rodina"].add(t)
    for line, t in sorted(trades.items()):
        ideas["Remeslá a postavenie v rodoch"].append(f"{line}: {', '.join(sorted(t))[:300]}")

    if not ideas:
        print("Zatiaľ nič – doplň do osôb dátumy narodenia, sobášov a úmrtí (fakty začínajúce *, ×, †).")
    for title, items in ideas.items():
        print(f"\n## {title}")
        for i in items[:12]:
            print(" -", i)
    print("\nSú to len námety z dát. Každý over v zápise, potom ho napíš ako krátky príbeh do data/zajimavosti.md.")


if __name__ == "__main__":
    main()
