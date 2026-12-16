#!/usr/bin/env python3
"""Strážca sieťových príkazov (voliteľný hook PreToolUse v .claude/settings.json projektu).

Zapína sa príkazom `novy_projekt.py <projekt> --hlidac`, vypína `--bez-hlidace`.
Skôr než Claude spustí príkaz v Bash alebo PowerShelli, strážca skontroluje, či nejde na web archívu mimo brzdu
(tools/slusne.py): curl/wget s adresou (aj za timeout, env, xargs…), Python skript so sieťovým importom alebo s curl,
shellový skript s curl či takým Pythonom, node s fetch, v PowerShelli
Invoke-WebRequest a podobne. Taký príkaz zamietne a Claudovi napíše, ako ho spustiť cez brzdu.
Sám nič nesťahuje a nikam nič neposiela. Je to textová heuristika, nie nepriestrelná ochrana.
Pri akejkoľvek vlastnej chybe príkaz pustí – pokazený strážca nesmie zablokovať prácu.
"""
import json, os, re, sys

# miesto, kde sa v shelli začína príkaz: začiatok, oddeľovač, $(…), text za bash -c / eval, find -exec
ZACIATOK = r"(?:^|[;&|(\n`{]|\b(?:bash|sh|zsh)\s+(?:-\w+\s+)*-\w*c\s+[\"']|\beval\s+[\"']?|\s-exec(?:dir)?\s)\s*"
# čo smie stáť pred príkazom: X=1, timeout 30, command, env, xargs -n1 …
PRED = (r"(?:(?:[A-Za-z_]\w*=(?:\"[^\"]*\"|'[^']*'|[^\s;&|\"']*)|if|while|until|then|do|else|elif|!|exec|command|builtin|env|time|"
        r"nohup|sudo|nice|caffeinate|g?timeout|stdbuf|xargs)(?:\s+(?:-\S+|\d\S*|\{\}|%))*\s+)*")
CESTA = r"(?:[^\s\"'=;|&()]*[/\\])?"
CMD = ZACIATOK + PRED + CESTA
CURL = re.compile(CMD + r"(curl|wget)(?:\.exe)?(?=\s|$)", re.I)
PYTHON = re.compile(CMD + r"(?:python(?:3(?:\.\d+)?)?|py)(?:\.exe)?(?:\s+-3)?(?=\s|$)", re.I)   # i python3.11
SHELL = re.compile(ZACIATOK + PRED + r"(?:(?:" + CESTA + r"(?:bash|sh|zsh)(?:\.exe)?|source|\.)\s+(?:-[a-zA-Z]+\s+)*([^\s;&|<>()-][^\s;&|<>()]*)"
                   r"|([^\s\"'=;|&()]*/[^\s\"'=;|&()]+\.sh)\b)")
HEREDOC_SHELL = re.compile(CMD + r"(?:bash|sh|zsh)(?=\s)(?!\s+-\w*c\b)[^|;&\n]*<<|\|\s*(?:bash|sh|zsh)\b")   # bash <<EOF, cat <<EOF | sh
NODE = re.compile(CMD + r"(?:node|deno|bun)(?:\.exe)?(?=\s)", re.I)
NODE_SIT = re.compile(r"\bfetch\s*\(|\bhttps?\s*\.\s*(?:get|request)\s*\(|"
                      r"(?:require\s*\(|\bfrom|\bimport)\s*\\?[\"'](?:node:)?(?:https?|undici|axios)\\?[\"']")
# curl alebo wget spustený z Pythonu: subprocess.run(["curl", …]), os.system("curl …")
PY_CURL = re.compile(r"^[^\"'`#\n]*\b(?:run|call|check_call|check_output|Popen|system|popen|getoutput)\(\s*\[?\s*[frbFRB]*\\?[\"']"
                     r"(?:[^\s\"']*/)?(?:curl|wget)\b", re.M)
SIT_MOD = r"(?:requests|httpx|aiohttp|urllib3|pycurl|socket|urllib\.request|http\.client)\b"
ZAC = r"(?:^|[;\"'])\s*"   # začátek řádku, příkazu za středníkem nebo kódu v python -c "…"


def _sit_py(zac):
    return re.compile(zac + r"from\s+" + SIT_MOD +
                      "|" + zac + r"import\s+(?:[\w.]+(?:\s+as\s+\w+)?\s*,\s*)*" + SIT_MOD +   # i „import json, urllib.request“
                      "|" + zac + r"from\s+(?:urllib\s+import\s+.*\brequest|http\s+import\s+.*\bclient)\b|urllib\.request\.|urlopen\(", re.M)


SIT_PY = _sit_py(ZAC)
SIT_PY_RADEK = _sit_py(r"(?:^|;)\s*")   # kód v heredocu: import jen na začátku řádku, ne „import http.client“ v řetězci
PS = re.compile(r"\b(Invoke-WebRequest|Invoke-RestMethod|iwr|irm|curl\.exe|wget|Start-BitsTransfer|Net\.WebClient|"
                r"HttpClient|DownloadString|DownloadFile)\b", re.I)
HOLY_HOST = re.compile(r"(?:^|\s)[\"']?((?:[a-z0-9-]+\.)+(?:cz|sk|eu|at|de|pl|hu|com|org|net))(?=[/:\s\"']|$)", re.I)   # bez https://
URL = re.compile(r"https?://([^/\s\"'`:;)]+)", re.I)
VOLNE = ("localhost", "127.0.0.1", "0.0.0.0", "netlify.app", "netlify.com", "workers.dev", "cloudflare.com", "github.com", "githubusercontent.com",
         "npmjs.org", "pypi.org", "pythonhosted.org")
RADA = ("Sieť na weby archívov len cez brzdu proti zablokovaniu (tools/slusne.py), aj pri pomocníkoch:\n"
        "  python3 -I tools/slusne.py curl …            namiesto curl/wget\n"
        "  python3 -I tools/slusne.py pracovni/x.py …   namiesto python3 pracovni/x.py (skript so sieťou)\n"
        "  python3 -I tools/slusne.py bash pracovni/x.sh …\n"
        "Nástroje v tools/ majú brzdu samy, spúšťaj ich normálne. Brzdu neobchádzaj (iný príkaz, prehliadač).")


def volny(host):
    host = host.lower().rstrip(".")
    return any(host == v or host.endswith("." + v) for v in VOLNE)


def jen_volne(text):
    hosts = URL.findall(text)
    return bool(hosts) and all(volny(h) for h in hosts)


def cist(path, cwd):
    try:
        with open(os.path.join(cwd, os.path.expanduser(path)), encoding="utf-8", errors="replace") as f:
            return f.read(500_000)
    except OSError:
        return ""


RETEZEC = re.compile(r'"(?:[^"\\]|\\.)*"|\'[^\']*\'')
SPUSTI_RETEZEC = re.compile(r"(?:(?<!\S)-\w*c|\beval)\s*$")
HEREDOC_TELO = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n(.*?)^\s*\1\s*$", re.S | re.M)
CES_BRZDU = re.compile(r"""(slusne\.py["']?\s+(?:bash|sh)\s+-\w*c\s+)('[^']*'|"(?:[^"\\`$]|\\.|\$(?!\())*")""")
CD = re.compile(ZACIATOK + r"(?:cd|pushd|Set-Location)\s+(\"[^\"]*\"|'[^']*'|[^\s;&|]+)")
PY_C = re.compile(r"""^((?:\s+-[IuBEsSOqvbdx]+|\s+-X\s+\S+|\s+-W\s+\S+)*)\s+-c\s*("(?:[^"\\]|\\.)*"|'[^']*'|\S+)""")


def bez_textu(cmd):
    """Príkaz s vymazaným obsahom textov v úvodzovkách („git commit -m "…; curl …"“ nič nespúšťa) – okrem textov,
    ktoré sa naozaj spustia: za `-c` (bash/sh -c) či `eval` a s `$(…)` alebo `…` vnútri úvodzoviek."""
    def nahrad(m):
        t = m.group(0)
        pred = cmd[max(0, m.start() - 60):m.start()]   # len koniec – celý začiatok by pri dlhom príkaze trval sekundy
        if not re.search(r"\s", t) and (pred.rstrip(" \t") or "\n")[-1] in ";&|(\n":
            return " " + t[1:-1] + " "   # "/usr/bin/curl" v úvodzovkách na mieste príkazu
        if SPUSTI_RETEZEC.search(pred) or (t[0] == '"' and ("$(" in t or "`" in t)):
            return t
        return t[0] + " " * (len(t) - 2) + t[-1]
    return RETEZEC.sub(nahrad, cmd)


def bez_heredocu(cmd):
    """Príkaz bez tiel heredocov, ktoré sú len text (správa commitu, obsah súboru). Telo ostane, keď ho vykoná shell:
    `bash <<EOF`, `cat > x.sh <<EOF … EOF; bash x.sh`, alebo $(…) v heredocu so značkou bez úvodzoviek."""
    out, kon = [], 0
    for m in HEREDOC_TELO.finditer(cmd):
        riadok = cmd[cmd.rfind("\n", 0, m.start()) + 1:m.start(2)]
        shell = HEREDOC_SHELL.search(riadok)
        doslova = re.match(r"<<-?\s*['\"]", m.group(0))
        if shell or SHELL.search(cmd[m.end():]) or (not doslova and re.search(r"\$\(|`", m.group(2))):
            continue
        out += [cmd[kon:m.start(2)], re.sub(r"[^\n]", "_", m.group(2))]   # nie medzery: dlhé medzery by regexy spomalili na sekundy
        kon = m.end(2)
    return "".join(out) + cmd[kon:]


def adresar(holy, cmd, pozice, cwd):
    """Priečinok, v ktorom príkaz na danej pozícii beží („cd pracovni && python3 x.py“)."""
    for m in CD.finditer(holy[:pozice]):
        cwd = os.path.join(cwd, os.path.expanduser(cmd[m.start(1):m.end(1)].strip("\"'")))
    return cwd


def python_argumenty(text):
    """Argumenty za prepínačmi Pythonu (-I, -O, -X utf8 …): prvý je skript, „-“, „-m“ alebo „-c“."""
    a = text.split()
    while a and a[0].startswith("-") and a[0] not in ("-", "-m") and not a[0].startswith("-c"):
        a = a[2:] if a[0] in ("-X", "-W") else a[1:]
    return a


def py_sit(kod, vzor=None):
    return bool((vzor or SIT_PY).search(kod) or PY_CURL.search(kod)) and not jen_volne(kod)


def python_kod(cmd, od):
    """Kód, ktorý Python spustený na pozícii `od` naozaj vykoná: text za -c (len prepínače Pythonu pred ním)
    a telá heredocov v príkaze (aj heredoc, ktorý skript ešte len zapisuje – súbor ešte neexistuje)."""
    m = PY_C.match(cmd[od:])
    return ([m.group(2).strip("\"'")] if m else []), [t for _, t in HEREDOC_TELO.findall(cmd)]


def posoudit(tool, cmd, cwd, hloubka=0):
    """Vráti dôvod zamietnutia, alebo None (pustiť)."""
    if tool == "Monitor":   # spouští příkaz v bashi stejně jako Bash
        tool = "Bash"
    if tool == "PowerShell":
        if not jen_volne(cmd):
            for usek in re.split(r"[;\n|]|&&", cmd):   # brzda v jednom príkaze nekryje ostatné
                if PS.search(usek) and "slusne.py" not in usek and not jen_volne(usek):
                    return "PowerShell sťahuje z webu mimo brzdu"
        tool = "Bash"   # python a curl.exe v PowerShellu posoudit stejně
    if tool != "Bash":
        return None
    text = CES_BRZDU.sub(lambda m: m.group(1) + " " * len(m.group(2)), bez_heredocu(cmd))
    holy = bez_textu(text)   # príkazy len tam, kde sa naozaj spúšťajú, nie v texte; dĺžka (pozície) sa nemení
    for m in CURL.finditer(holy):
        zbytek = re.split(r"[;&|\n]", cmd[m.end():], maxsplit=1)[0]
        hosty = URL.findall(zbytek) + HOLY_HOST.findall(URL.sub(" ", zbytek))
        if re.search(r"\bxargs\b", m.group(0)) or re.search(r"\s(?:-K|--config)\b", zbytek):   # adresy prídu odinakiaľ
            if not jen_volne(cmd):
                return f"{m.group(1)} priamo na web"
        elif (hosty or "$" in zbytek) and not (hosty and all(volny(h) for h in hosty)):
            return f"{m.group(1)} priamo na web"
    for m in PYTHON.finditer(holy):
        usek = re.split(r"[;&|\n]", cmd[m.end():], maxsplit=1)[0]
        args = python_argumenty(usek)
        kde = adresar(holy, cmd, m.end(), cwd)
        prvy = args[0].strip("\"'") if args else ""
        if prvy.endswith("slusne.py") or prvy == "-m":
            continue
        if prvy.endswith(".py"):
            obsah = cist(prvy, kde)
            if "import slusne" in obsah:          # nástroje v tools/ se brzdí samy
                continue
            if py_sit(obsah):   # síť jen na povolené weby (verze.py → GitHub) projde
                return f"Python skript {prvy} používa sieť"
        c_kod, heredocy = python_kod(cmd, m.end())   # jen kód, který Python opravdu spustí, ne zbytek příkazu
        if (prvy in ("", "-") or prvy[0] == "<") and not heredocy:   # kód na standardním vstupu
            vstup = re.search(r"(?<!<)<\s*([^\s<;&|]+)", usek)
            if vstup:
                c_kod.append(cist(vstup.group(1).strip("\"'"), kde))
            else:
                c_kod.append(cmd)
                c_kod += [cist(s, kde) for s in re.findall(r"[^\s;&|\"']+\.py\b", cmd[:m.start()])]   # cat x.py | python3
        if any(py_sit(k) for k in c_kod) or any(py_sit(k, SIT_PY_RADEK) for k in heredocy):
            return "Python so sieťovým importom priamo v príkaze"
    for m in NODE.finditer(holy):
        usek = cmd[m.end():].split("\n", 1)[0]
        soubor = re.match(r"\s+(?:-\S+\s+)*([^\s;&|\"']+\.[cm]?[jt]s)\b", usek)
        if soubor:
            kod = cist(soubor.group(1), adresar(holy, cmd, m.end(), cwd))
        elif re.match(r"\s+(?:-\S+\s+)*(?:-e|-p|-pe|--eval|--print|eval|-|<<)(?=[\s'\"=]|$)", usek):
            kod = cmd[m.end():]
        else:
            continue
        if NODE_SIT.search(kod) and not jen_volne(kod):
            return "node sťahuje z webu mimo brzdu"
    for m in SHELL.finditer(holy):
        skript = (m.group(1) or m.group(2)).strip("\"'")
        obsah = cist(skript, adresar(holy, cmd, m.end(), cwd))
        if not obsah or "\0" in obsah or ("slusne.py" in obsah and re.search(r"\bcurl\s*\(\)", obsah)):   # vlastná curl() cez brzdu
            continue
        duvod = posoudit("Bash", obsah, cwd, hloubka + 1) if hloubka < 3 else None
        if duvod:
            return f"shellový skript {skript}: {duvod}"
    return None


def main():
    try:
        if hasattr(sys.stdin, "reconfigure"):   # Claude Code posílá UTF-8; na Windows by se četl v cp1250
            sys.stdin.reconfigure(encoding="utf-8-sig")
        vstup = json.load(sys.stdin)
        tool = vstup.get("tool_name", "")
        cmd = (vstup.get("tool_input") or {}).get("command", "") or ""
        duvod = posoudit(tool, cmd, vstup.get("cwd") or os.getcwd())
    except Exception:          # rozbitý hlídač příkaz pustí
        return 0
    if duvod:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": f"Strážca siete: {duvod}.\n{RADA}"}}))   # \uXXXX: čeština projde i v cp1250
    return 0


if __name__ == "__main__":
    sys.exit(main())
