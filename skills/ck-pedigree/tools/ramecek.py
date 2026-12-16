#!/usr/bin/env python3
"""Rámček zvýraznenia – ktoré miesto výrezu čítame (data/zvyrazneni.json).

Použitie:
  ramecek.py <klic> x0,y0,x1,y1 [x0,y0,x1,y1 ...] [--pozn "poznámka"]
      súradnice sú zlomky šírky a výšky obrázka vyrezy/<klic>.jpg (0..1)
      Zapíše rámček a vytvorí kontrolný obrázok pracovni/ramecek_<klic>.jpg – VŽDY si ho prezri,
      či rámček naozaj obopína celý čítaný zápis (meno, dátumy, rodičov, poznámky na okraji).
      Bez --pozn zostane doterajšia poznámka (zmaže ju --pozn "").
  ramecek.py <klic> --nahled      len znova vytvorí kontrolný obrázok
"""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I nepridá priečinok nástroja
import obrazky
for _s in (sys.stdout, sys.stderr):   # UTF-8 výstup i na Windows bez -X utf8 (cp1250 neumí třeba „→“)
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "data", "zvyrazneni.json")


def preview(key, boxes):
    MAGICK = obrazky.nastroj()   # None = Pillow (bez ImageMagicku)
    src = os.path.join(ROOT, "vyrezy", key + ".jpg")
    out = os.path.join(ROOT, "pracovni", f"ramecek_{key}.jpg")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if MAGICK is None:
        obrazky.uloz_jpg(obrazky.ramceky(obrazky.otvor(src, otoc=False), boxes), out, 90)
        return out
    w, h = (int(v) for v in subprocess.run([MAGICK, src + "[0]", "-format", "%w %h", "info:"],
                                            capture_output=True, text=True, check=True).stdout.split())
    cmd = [MAGICK, src, "-fill", "none", "-stroke", "#d7302a", "-strokewidth", str(max(3, w // 400))]
    for x0, y0, x1, y1 in boxes:
        cmd += ["-draw", f"rectangle {x0 * w:.0f},{y0 * h:.0f},{x1 * w:.0f},{y1 * h:.0f}"]
    subprocess.run(cmd + [out], check=True)
    return out


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    key = obrazky.over_kluc(sys.argv[1])
    obrazky.nastroj()   # bez ImageMagicku i Pillow skončit (alebo Pillow doinštalovať) dřív, než se rámeček zapíše
    if not os.path.exists(os.path.join(ROOT, "vyrezy", key + ".jpg")):   # rámeček se kreslí do výřezu – nejdřív výřez
        sys.exit(f"Chýba výrez vyrezy/{key}.jpg – najprv ho urob (tools/vyrez.py), potom rámček. Nič som nezapísal.")
    data = json.load(open(PATH, encoding="utf-8-sig")) if os.path.exists(PATH) else {}
    if sys.argv[2] == "--nahled":
        print(preview(key, data.get(key, {}).get("boxes", [])))
        return
    args, note = sys.argv[2:], None
    if "--pozn" in args:
        i = args.index("--pozn")
        if i + 1 >= len(args):
            sys.exit('--pozn potrebuje text, napr. --pozn "okraj vpravo nečitateľný"')
        note = args[i + 1]
        args = args[:i] + args[i + 2:]
    try:
        boxes = [[round(float(v), 3) for v in a.split(",")] for a in args]
    except ValueError:
        sys.exit(f"Rámčeky musia byť čísla x0,y0,x1,y1 (zlomky 0..1, desatinná bodka), nie {' '.join(args)}")
    if not boxes:
        sys.exit(__doc__)
    for b in boxes:
        if len(b) != 4 or not (0 <= b[0] < b[2] <= 1 and 0 <= b[1] < b[3] <= 1):
            sys.exit(f"Zlý rámček {b}: musí byť x0,y0,x1,y1 v rozsahu 0..1 a x0<x1, y0<y1")
    stara = (data.get(key) or {}).get("note") or ""
    if note is None and stara:   # nový rámček poznámku nemaže; zmazať ju: --pozn ""
        print(f"poznámka zostala: {stara}")
    data[key] = dict(boxes=boxes, status="ok", note=stara if note is None else note)
    tmp = PATH + ".tmp"   # celý súbor naraz – prerušenie nesmie nechať useknutý zoznam všetkých rámčekov
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, PATH)
    print("zapísané; skontroluj:", preview(key, boxes))


if __name__ == "__main__":
    main()
