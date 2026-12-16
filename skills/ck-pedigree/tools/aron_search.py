#!/usr/bin/env python3
"""Hľadanie zväzkov na portáli ARON (SOA Zámrsk, fond Sbírka matrik Východočeského kraje).
Použitie: aron_search.py "<text v popise, napr. obec>" [filter názvu fondu] [max]
  Viac slov oddelených čiarkou musí byť v popise všetky: "Vinice,Hořice" = Vinice vo farnosti Hořice
  (rovnomenných obcí býva viac – výsledky sú preto zoradené podľa farnosti / prvej obce v popise).
Vypíše: apu_id | signatúra, druh a roky | popis (obce, ktoré zväzok pokrýva).
Vypisuje aj zväzky bez snímok (hlavne 20. storočie) – či je zväzok online, ukáže `aron_img.py <apu_id> info` (scans: 0 = nie je)."""
import http.client, json, re, sys, time, urllib.error, urllib.request
if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):   # nápověda místo pádu
    sys.exit(__doc__.strip())
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import slusne  # noqa: E402 – brzda proti zablokování archivem (společný limit dotazů, tools/slusne.py)
for _s in (sys.stdout, sys.stderr):   # UTF-8 výstup i na Windows bez -X utf8 (cp1250 neumí třeba „→“)
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

API = "https://aron.vychodoceskearchivy.cz/api/aron"

def post(path, body, tries=3):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    for attempt in range(tries):   # ARON občas neodpoví (timeout) – zkusit znovu s pauzou
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)
        except (OSError, http.client.HTTPException) as e:
            if isinstance(e, urllib.error.HTTPError) and e.code < 500:   # 403, 404: opakovanie nepomôže, len zaťažuje
                raise
            if attempt == tries - 1:
                raise
            time.sleep(5 * (attempt + 1))

def search(desc, name="Sbírka matrik Východočeského kraje", maxn=500):
    out, offset = [], 0
    while True:
        d = post("/apu/listview?listType=SEARCH", {
            "filters": [{"field": "type", "operation": "EQ", "value": "ARCH_DESC"},
                        {"operation": "FTXF", "field": "name", "value": name},
                        *({"operation": "FTXF", "field": "description", "value": w.strip()}
                          for w in desc.split(",") if w.strip())],
            "sort": [], "offset": offset, "size": 100, "aggregations": []})
        items = d.get("items", [])
        out += items
        offset += len(items)
        if not items or offset >= min(d.get("count", 0), maxn):
            return out, d.get("count")

def place(desc):
    """Kľúč na zoradenie: popis bez úvodného druhu knihy („římskokatolická matrika NAROZENÝCH, …“), t. j. od farnosti / prvej obce."""
    parts = (desc or "").split(", ")
    while parts and re.search(r"matrika|index", parts[0]):
        parts.pop(0)
    return re.sub(r"^\(?(farnost|soudní okres) ", "", ", ".join(parts))

if __name__ == "__main__":
    desc = sys.argv[1]
    name = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] else "Sbírka matrik Východočeského kraje"
    maxn = int(sys.argv[3]) if len(sys.argv) > 3 else 500
    items, cnt = search(desc, name, maxn)
    print("count", cnt)
    if cnt:   # ck-pedigree: index hľadania vracia aj zväzky, ktoré ARON medzitým zrušil (/apu/<id> → HTTP 404)
        print("pozn.: index môže obsahovať zrušené zväzky – pred čítaním over `aron_img.py <apu> info` "
              "(„v ARONe nie je“ = zväzok zmizol; zapíš do plánu „skúsiť neskôr“).")
    for i in sorted(items, key=lambda i: (place(i.get("description")), i["name"])):
        n = i["name"].split(": ", 1)[-1]
        print(i["id"], "|", n.replace("Sbírka matrik Východočeského kraje, ", ""), "|", (i.get("description") or "")[:220])
