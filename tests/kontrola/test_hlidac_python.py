"""Test: kontrola.py upozorní, keď strážca siete (hook v .claude/settings.json) nemá na tomto počítači funkčný Python.

Z koreňa repozitára:
  python3 -I tests/kontrola/test_hlidac_python.py skills/ck-pedigree
  (Windows: python -I -X utf8 …)
Postaví projekt s ukážkovými dátami a strážcom siete (novy_projekt.py --ukazka --hlidac), potom hook prepíše na
neexistujúci Python a skontroluje výpis. Nič nestahuje.
"""
import json, os, shutil, subprocess, sys, tempfile

SKILL = os.path.abspath(sys.argv[1])
PY = [sys.executable, "-I", "-X", "utf8"]
VYSLEDKY = []


def ma(nazev, ok, detail=""):
    ok = bool(ok)
    VYSLEDKY.append(ok)
    print(("OK  " if ok else "CHYBA ") + nazev + ("" if ok else f"\n    {str(detail)[-1500:]}"))


tmp = tempfile.mkdtemp(prefix="hlidac_py_")
d = os.path.join(tmp, "projekt")
try:
    subprocess.run(PY + [os.path.join(SKILL, "tools", "novy_projekt.py"), d, "--ukazka", "--hlidac"],
                   capture_output=True, check=True)
    sett = os.path.join(d, ".claude", "settings.json")

    def kontrola():
        return subprocess.run(PY + [os.path.join(d, "tools", "kontrola.py")], capture_output=True, text=True,
                              encoding="utf-8").stdout

    ma("hook z novy_projekt.py: bez upozornenia", "strážca siete sa na tomto počítači nespustí" not in kontrola(),
       kontrola()[-800:])
    data = json.load(open(sett, encoding="utf-8"))
    hook = data["hooks"]["PreToolUse"][0]["hooks"][0]
    zly = os.path.join(tmp, "neexistuje", "python.exe" if os.name == "nt" else "python3")
    if "args" in hook:
        hook["command"] = zly
    else:
        hook["command"] = hook["command"].replace(hook["command"].split('"')[1], zly, 1)
    json.dump(data, open(sett, "w", encoding="utf-8"), ensure_ascii=False)
    out = kontrola()
    ma("neexistujúci Python v hooku: upozornenie s návodom na aktualizáciu",
       "strážca siete sa na tomto počítači nespustí" in out and "novy_projekt.py" in out, out[-800:])
    hook["command"] = 'python-ktory-neexistuje -I -c "pass hlidac_site.py"'
    hook.pop("args", None)
    json.dump(data, open(sett, "w", encoding="utf-8"), ensure_ascii=False)
    ma("príkaz mimo PATH: upozornenie", "„python-ktory-neexistuje“" in kontrola(), kontrola()[-800:])
    os.remove(sett)
    ma("bez .claude/settings.json: bez upozornenia", "strážca siete" not in kontrola())
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n{sum(VYSLEDKY)} z {len(VYSLEDKY)} v poriadku")
sys.exit(0 if all(VYSLEDKY) else 1)
