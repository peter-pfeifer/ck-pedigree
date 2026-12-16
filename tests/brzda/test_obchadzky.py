"""Brzda a cesty okolo nej (audit 008, S5, S7, S8): curl cez shell z Pythonu, wget, python v shellovom skripte,
knižnice mimo http.client, http:// cez proxy, opakovanie po 404 v nástrojoch ARON.

Z koreňa repozitára:  python3 -I tests/brzda/test_obchadzky.py skills/ck-pedigree/tools
Na sieť nejde nič: curl je podvrhnutý (SLUSNE_CURL), „proxy“ beží na tomto počítači, adresy *.example.cz sú vymyslené.
"""
import http.client, http.server, importlib.util, json, os, shutil, subprocess, sys, tempfile, threading, urllib.error

TOOLS = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "skills/ck-pedigree/tools")
SLUSNE = os.path.join(TOOLS, "slusne.py")
V = []


def ma(nazev, ok, detail=""):
    V.append(bool(ok))
    print(("OK  " if ok else "CHYBA ") + nazev + ("" if ok else f"\n    {str(detail)[-1500:]}"))


tmp = os.path.realpath(tempfile.mkdtemp(prefix="obchadzky_"))
LOG = os.path.join(tmp, "log")
FAKE = os.path.join(tmp, "curl_podvrh")
with open(FAKE, "w", encoding="utf-8", newline="\n") as f:
    f.write(f'#!/bin/sh\nif [ "$1" = --version ]; then echo "curl 8.5.0 (podvrh)"; exit 0; fi\necho "$@" >> "{LOG}"\necho TELO\n')
os.chmod(FAKE, 0o755)
PROXY = []


class Proxy(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        PROXY.append(self.path)
        self.send_response(429 if "odmieta" in self.path else 200)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *a):
        pass


def pis(jm, text):
    p = os.path.join(tmp, jm)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return p


def spust(*a, stav="a", **env):
    open(LOG, "w").close()
    r = subprocess.run([sys.executable, "-I", "-X", "utf8", SLUSNE, *a], capture_output=True, encoding="utf-8", cwd=tmp,
                       env=dict(os.environ, SLUSNE_CURL=FAKE, SLUSNE_STAV=os.path.join(tmp, "stav_" + stav), **env))
    return r.returncode, r.stdout + r.stderr, open(LOG, encoding="utf-8").read()


ZAK = "https://www.mza.cz/actapublica/matrika/detail/1"   # brzda ho zakazuje: podvrhnutý curl sa nesmie zavolať
DOB = "https://volny.example.cz/x"
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Proxy)
threading.Thread(target=srv.serve_forever, daemon=True).start()
try:
    # --- S7: Python → shell → curl ---
    for jm, kod in (("shell=True", "import subprocess\nsubprocess.run('curl -s {u}', shell=True)\n"),
                    ("os.system", "import os\nos.system('curl -s {u}')\n"),
                    ("zoznam", "import subprocess\nsubprocess.run(['curl', '-s', '{u}'])\n")):
        p = pis("x.py", kod.replace("{u}", ZAK))
        _, out, log = spust(p)
        ma(f"S7: curl z Pythonu cez {jm}: zakázaný web sa nezavolá", not log and "MZA" in out, (out, log))
        p = pis("x.py", kod.replace("{u}", DOB))
        _, out, log = spust(p)
        ma(f"S7: curl z Pythonu cez {jm}: povolený ide cez brzdu", DOB in log and "@@slusne" in log and "TELO" in out, (out, log))
    _, out, log = spust("-c", f"import os; os.system('curl -s {ZAK}')")
    ma("S7: to isté v kóde za -c", not log and "MZA" in out, (out, log))
    _, out, _ = spust("-c", "import subprocess; print(subprocess.run(['wget', 'https://volny.example.cz/x']).returncode)")
    ma("S7: wget z Pythonu skončí radou", "použi curl" in out and "2" in out, out)

    # --- S7: shellový skript ---
    _, out, log = spust("bash", pis("x.sh", f"wget {DOB}\necho kod $?\n"))
    ma("S7: wget v skripte skončí radou", "použi curl" in out and "kod 2" in out, out)
    kod, out, log = spust("bash", pis("x.sh", f"echo zaciatok\n/usr/bin/curl -s {DOB}\n"))
    ma("S7: curl plnou cestou v skripte → odmietne skôr, než sa spustí", kod == 2 and "plnou cestou" in out
       and "zaciatok" not in out, out)
    kod, out, _ = spust("bash", pis("x.sh", "# kedysi /usr/bin/curl\necho ide\n"))
    ma("S7: plná cesta len v komentári nevadí", kod == 0 and "ide" in out, out)
    pis("siet.py", "import sys, urllib.request\nprint('argumenty', sys.argv[1:])\n"
        f"urllib.request.urlopen('{ZAK}', timeout=5)\n")
    for volanie in ("python3 siet.py a 'b c'", "python3 -I siet.py a 'b c'", "X=1 python3 -X utf8 siet.py a 'b c'"):
        kod, out, _ = spust("bash", pis("x.sh", volanie + "\n"))
        ma(f"S7: {volanie.split(' siet')[0]} v skripte má brzdu", kod == 3 and "MZA" in out and "['a', 'b c']" in out, out)
    kod, out, _ = spust("bash", pis("x.sh", f"python3 - <<'EOF'\nimport urllib.request\nurllib.request.urlopen('{ZAK}', timeout=5)\nEOF\n"))
    ma("S7: python3 - <<EOF v skripte má brzdu", kod == 3 and "MZA" in out, out)
    kod, out, _ = spust("bash", pis("x.sh", "python3 --version\necho 'print(40+2)' | python3\npython3 -c 'import sys; sys.exit(7)'\n"))
    ma("S7: obyčajný python v skripte funguje (--version, rúra, návratový kód)", kod == 7 and "Python 3" in out and "42" in out, out)
    pis("vnutro.sh", f"curl -s {DOB}\npython3 siet.py\n")
    kod, out, log = spust(pis("x.py", "import subprocess, sys\nsys.exit(subprocess.run('bash vnutro.sh', shell=True).returncode)\n"))
    ma("S7: Python → bash → curl aj python: všetko cez brzdu", kod == 3 and "@@slusne" in log and "MZA" in out, (kod, out, log))
    pred = [d for d in os.listdir(tempfile.gettempdir()) if d.startswith("slusne_")]
    spust("-c", "print(1)")
    ma("S7: dočasný priečinok po sebe uprace", len([d for d in os.listdir(tempfile.gettempdir()) if d.startswith("slusne_")]) <= len(pred))
    for kniznica in ("httpx", "aiohttp", "pycurl"):
        kod, out, _ = spust("-c", f"import {kniznica}")
        ma(f"S7: import {kniznica} → zrozumiteľná hláška", kod != 0 and "nevie spomaliť" in out, out)

    # --- S8: http:// cez proxy ---
    PR = {"http_proxy": f"http://127.0.0.1:{srv.server_port}", "no_proxy": ""}
    KOD = "import urllib.request\ntry:\n    print(urllib.request.urlopen('%s', timeout=5).status)\nexcept OSError as e:\n    print(e)\n"
    kod, out, _ = spust("-c", KOD % "http://odmieta.example.cz/x", stav="p", **PR)
    stavy = os.listdir(os.path.join(tmp, "stav_p"))
    ma("S8: 429 cez proxy zastaví archív, nie proxy", kod == 3 and "odmieta.example.cz je zastavený" in out
       and "odmieta.example.cz.json" in stavy, (kod, out, stavy))
    n = len(PROXY)
    kod, out, _ = spust("-c", KOD % "http://odmieta.example.cz/y", stav="p", **PR)
    ma("S8: druhý dopyt už na proxy nejde", kod == 3 and len(PROXY) == n, (out, PROXY))
    kod, out, _ = spust("-c", KOD % "http://iny.example.cz/x", stav="p", **PR)
    ma("S8: iný archív cez tú istú proxy ide ďalej", kod == 0 and "200" in out, out)
    kod, out, _ = spust("-c", KOD % ZAK.replace("https", "http"), stav="p", **PR)
    ma("S8: zákaz webu platí aj cez proxy", kod == 3 and "MZA" in out, out)

    # --- S5: ARON – opakovanie ---
    os.environ["SLUSNE_STAV"] = os.path.join(tmp, "stav_aron")
    sys.path.insert(0, TOOLS)

    def nacti(jm):
        argv, sys.argv = sys.argv, [jm, "x", "info"]
        try:
            s = importlib.util.spec_from_file_location(jm[:-3], os.path.join(TOOLS, jm))
            m = importlib.util.module_from_spec(s)
            s.loader.exec_module(m)
            return m
        finally:
            sys.argv = argv

    for jm, volaj in (("aron_img.py", lambda m: m.get("https://aron.example.cz/x")),
                      ("aron_search.py", lambda m: m.post("/x", {}))):
        zdroj = open(os.path.join(TOOLS, jm), encoding="utf-8").read()
        if jm == "aron_search.py":   # skript bez main(): vziať len funkciu post()
            m = type(sys)("aron_search")
            i = zdroj.index("def post(")
            exec("import http.client, json, time, urllib.error, urllib.request\nAPI = 'https://aron.example.cz'\n"
                 + zdroj[i:zdroj.index("\ndef ", i + 5)], m.__dict__)
        else:
            m = nacti(jm)
        m.time = type("T", (), {"sleep": staticmethod(lambda s: None)})
        for popis, chyba, cakam in (("404 sa neopakuje", urllib.error.HTTPError("u", 404, "nie je", {}, None), 1),
                                    ("500 sa opakuje", urllib.error.HTTPError("u", 500, "chyba", {}, None), 3),
                                    ("useknutý prenos sa opakuje", http.client.IncompleteRead(b"x"), 3)):
            pokusy = []

            def urlopen(*a, **k):
                pokusy.append(1)
                raise chyba
            puvodni, m.urllib.request.urlopen = m.urllib.request.urlopen, urlopen
            try:
                volaj(m)
                vysledok = None
            except Exception as e:
                vysledok = e
            finally:
                m.urllib.request.urlopen = puvodni
            ma(f"S5: {jm}: {popis}", vysledok is chyba and (len(pokusy) == 1 if cakam == 1 else len(pokusy) >= 3), (pokusy, vysledok))
finally:
    srv.shutdown()
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n{sum(V)} z {len(V)} v poriadku")
sys.exit(0 if all(V) else 1)
