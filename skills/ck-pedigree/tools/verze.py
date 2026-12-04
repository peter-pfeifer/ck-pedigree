#!/usr/bin/env python3
"""Kontrola verzie na začiatku konverzácie: nainštalovaný skill × projekt × najnovšie vydanie na GitHube.
Použitie: python3 -I <skill>/tools/verze.py [<priečinok projektu>]

GitHubu sa pýta najviac raz za 24 hodín (medzipamäť ~/.cache/rodokmen_verze.json, Windows %LOCALAPPDATA%),
bez siete alebo pri chybe sa ho jednoducho nespýta. Posledný riadok začína „→“ a kľúčovým slovom pre Clauda:
  NOVA_VERZE_SKILLU   na GitHube je novšia verzia než nainštalovaný skill – nech používateľ aktualizuje skill
                      (projekt sa potom aktualizuje z nového skillu, nie z GitHubu)
  AKTUALIZUJ_PROJEKT  nainštalovaný skill je novší než projekt – ponúkni novy_projekt.py
  PROJEKT_NOVEJSI     projekt vznikol novším skillom než ten nainštalovaný (stará kópia skillu) – projekt nemeniť
  SKILL_NEZJISTEN     spustené z kópie v projekte a nainštalovaný skill sa nenašiel – verzia skillu neoverená
  AKTUALNI            všetko sedí
Kópia v tools/ projektu nájde nainštalovaný skill sama (register pluginov Claude Code, ~/.claude/skills/ck-pedigree).
Kód je vždy 0 (kontrola nesmie zastaviť prácu).
"""
import glob, json, os, re, sys, time, urllib.request
if sys.argv[1:2] in (["-h"], ["--help"]):   # nápověda místo kontroly (jinak by „--help“ bral jako složku projektu)
    print(__doc__.strip())
    sys.exit(0)   # kód vždy 0, viz výše
if len(sys.argv) > 1 and (sys.argv[1].startswith("-") or not os.path.isdir(sys.argv[1])):
    print(f"verze.py: „{sys.argv[1]}“ nie je priečinok projektu – zadaj cestu k priečinku projektu (alebo nič).")
    sys.exit(0)

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = os.environ.get("RODOKMEN_VERZE_URL", "https://api.github.com/repos/peter-pfeifer/ck-pedigree/releases/latest")
CACHE = os.path.join(os.environ.get("RODOKMEN_CACHE") or os.environ.get("LOCALAPPDATA")
                     or os.path.join(os.path.expanduser("~"), ".cache"), "rodokmen_verze.json")
DEN = 24 * 3600


def cislo(v):
    """„v0.10.0“ → (0, 10, 0); nezrozumiteľná verzia → None."""
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", (v or "").strip())
    return tuple(int(x) for x in m.groups()) if m else None


def cti(cesta):
    try:
        with open(cesta, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return None


def github():
    """Najnovšie vydanie na GitHube (text verzie) alebo None; najviac jeden dopyt za 24 hodín."""
    try:
        with open(CACHE, encoding="utf-8") as f:
            c = json.load(f)
        # ck-pedigree: mezipaměť platí jen pro tutéž adresu (po přechodu z jiného skillu nebo s RODOKMEN_VERZE_URL)
        if time.time() - c.get("cas", 0) < DEN and cislo(c.get("verze")) and c.get("url") == URL:
            return c["verze"]
    except (OSError, ValueError, AttributeError):
        pass
    try:
        req = urllib.request.Request(URL, headers={"User-Agent": "ck-pedigree", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=8) as r:
            verze = json.load(r).get("tag_name", "").lstrip("v")
    except Exception:
        return None
    if not cislo(verze):
        return None
    try:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE, "w", encoding="utf-8") as f:
            json.dump({"cas": time.time(), "verze": verze, "url": URL}, f)
    except OSError:
        pass
    return verze


def nainstalovany(projekt_dir):
    """Kópia v tools/ projektu nemá vedľa seba VERZE – nájde nainštalovaný skill: plugin z registra Claude Code
    (pre tento projekt, inak pre používateľa), alebo ručne skopírovaný ~/.claude/skills/ck-pedigree. Vráti (verzia, cesta)."""
    cfg = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    projekt = os.path.realpath(projekt_dir) if projekt_dir else None
    try:
        with open(os.path.join(cfg, "plugins", "installed_plugins.json"), encoding="utf-8") as f:
            zaznamy = json.load(f).get("plugins", {}).get("ck-pedigree@ck-pedigree", [])
    except (OSError, ValueError, AttributeError):
        zaznamy = []
    poradi = []
    for z in zaznamy if isinstance(zaznamy, list) else []:
        pp = z.get("projectPath")
        if pp and projekt and os.path.realpath(pp) == projekt:
            poradi.insert(0, z)                      # instalace pro tento projekt má přednost
        elif z.get("scope") == "user":
            poradi.append(z)
    for z in poradi:
        cesta = os.path.join(z.get("installPath", ""), "skills", "ck-pedigree")
        verze = cti(os.path.join(cesta, "VERZE")) or z.get("version")
        if cislo(verze):
            return verze, cesta
    rucne = os.path.join(cfg, "skills", "ck-pedigree")
    verze = cti(os.path.join(rucne, "VERZE"))
    if cislo(verze):
        return verze, rucne
    return desktop()


def desktop():
    """Skill pri účte v aplikácii Claude desktop (Windows %LOCALAPPDATA%\\Claude-Data\\claude_…\\rpm\\…\\plugin_…\\
    skills\\rodokmen, podobne na macOS) – najvyššia nájdená verzia, inak (None, None)."""
    zaklady = [os.path.join(os.environ.get("LOCALAPPDATA", ""), "Claude-Data"),
               os.path.join(os.path.expanduser("~"), "Library", "Application Support", "Claude-Data")]
    nalez = []
    for z in zaklady:
        if not os.path.isdir(z):
            continue
        for vzor in ("*/rpm/plugin_*", "*/rpm/*/plugin_*", "*/rpm/*/*/plugin_*"):
            for d in glob.glob(os.path.join(z, vzor, "skills", "ck-pedigree")):
                v = cti(os.path.join(d, "VERZE"))
                if cislo(v):
                    nalez.append((cislo(v), v, d))
    if not nalez:
        return None, None
    _, v, d = max(nalez)
    return v, d


def main():
    global SKILL
    skill = cti(os.path.join(SKILL, "VERZE"))
    if skill is None:   # spuštěno z kopie v tools/ projektu
        skill, nalezeny = nainstalovany(sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(SKILL))
        if nalezeny:
            SKILL = nalezeny
    projekt_dir = sys.argv[1] if len(sys.argv) > 1 else None
    projekt = cti(os.path.join(projekt_dir, ".skill_verze")) if projekt_dir else None
    gh = github()

    print(f"Skill (nainštalovaný): {skill}")
    if projekt_dir:
        print(f"Projekt: {projekt or 'bez .skill_verze (starší než 0.4)'}")
    print(f"GitHub (najnovšie vydanie): {gh or 'nezistené (bez siete alebo GitHub neodpovedal)'}")

    s, p, g = cislo(skill), cislo(projekt), cislo(gh)
    if g and s and g > s:
        if os.sep + "plugins" + os.sep in SKILL:   # nainstalovaný jako plugin (…/.claude/plugins/…)
            jak = ("ako plugin: `claude plugin marketplace update ck-pedigree` a `claude plugin update\n"
                   "  ck-pedigree@ck-pedigree`, potom reštart Claude Code (natrvalo: v /plugin zapnúť automatické aktualizácie;\n"
                   "  keď príkaz `claude` nejde spustiť, rovnaké príkazy idú v Claude Code cez /plugin)")
        else:                                       # nakopírovaný ručně (~/.claude/skills/ck-pedigree …)
            jak = (f"ručne skopírovaný skill ({SKILL}): stiahnuť novú verziu z https://github.com/peter-pfeifer/ck-pedigree\n"
                   "  (Code → Download ZIP), priečinkom skills/ck-pedigree nahradiť ten súčasný a reštartovať Claude")
        print(f"→ NOVA_VERZE_SKILLU: vyšla verzia {gh}, nainštalovaný skill je {skill}. Povedz to používateľovi jednou vetou a poraď,\n"
              f"  ako skill aktualizovať – {jak}. Projekt aktualizuj až z nového skillu.")
    elif projekt_dir and p and s and p > s:
        print(f"→ PROJEKT_NOVEJSI: projekt je z verzie {projekt}, nainštalovaný skill je starší ({skill}). Projekt neaktualizuj\n"
              "  (vrátil by si ho k staršej verzii); nech používateľ aktualizuje skill (pozri README, časť Inštalácia).")
    elif projekt_dir and s and (not p or s > p):
        print(f"→ AKTUALIZUJ_PROJEKT: skill {skill} je novší než projekt. Ponúkni aktualizáciu projektu:\n"
              f"  python3 -I {os.path.join(SKILL, 'tools', 'novy_projekt.py')} <priečinok projektu>")
    elif not s:
        print("→ SKILL_NEZJISTEN: nainštalovaný skill som nenašiel, verziu skillu neporovnávam. Spusti kontrolu z priečinka\n"
              "  skillu: python3 -I SKILL_DIR/tools/verze.py <priečinok projektu>")
    else:
        print("→ AKTUALNI")


if __name__ == "__main__":
    main()
