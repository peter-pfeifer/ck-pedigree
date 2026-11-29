#!/usr/bin/env python3
"""Z hotového GEDCOM (tools/ged_export.py) vybere jednu osobu a všechny její potomky.

Použití (z kořene projektu):
  python3 -I tools/ged_potomci.py <vstup.ged> <@I16@> <vystup.ged> [--bez-partnerov]
      Osobu lze zadat jako @I16@ nebo jen číslem 16. Ponechá osobu, její potomky (přes rodiny FAM:
      HUSB/WIFE → CHIL) a jejich manžele/manželky (s --bez-partnerov jen pokrevní potomky). Rodiny, ve kterých
      není rodičem potomek, vypadnou (např. rodiče manželů, jiná manželství manželů); odkazy FAMC/FAMS/ASSO
      na vypadlé záznamy se smažou. Zdroje (SOUR), archivy (REPO) a jiné záznamy zůstanou, jen když na ně něco
      z vybraných osob či rodin odkazuje. Vstup je .ged (export s --bez-obrazku, nebo rodokmen.ged ze složky
      po --slozka; cesty k obrázkům zůstanou, jak jsou).
"""
import re
import sys


def parse(path):
    head, recs, order = [], {}, []
    cur = None
    for ln in open(path, encoding="utf-8-sig").read().splitlines():
        m = re.match(r"^0 (@[^@]+@) (\w+)", ln)
        if m:
            cur = m.group(1)
            recs[cur] = (m.group(2), [ln])
            order.append(cur)
        elif ln.startswith("0 "):
            cur = None
            if ln.strip() != "0 TRLR":
                head.append(ln)
        elif cur:
            recs[cur][1].append(ln)
        else:
            head.append(ln)
    return head, recs, order


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if len(a) != 3:
        sys.exit(__doc__)
    src, root, out = a
    if root.isdigit():
        root = f"@I{root}@"
    partneri = "--bez-partnerov" not in sys.argv
    head, recs, order = parse(src)
    if root not in recs:
        sys.exit(f"Osoba {root} ve vstupu není.")
    fam = {}
    for k, (typ, lines) in recs.items():
        if typ == "FAM":
            fam[k] = {tag: [l.split()[2] for l in lines if l.startswith(f"1 {tag} ")] for tag in ("HUSB", "WIFE", "CHIL")}
    fams_of = {}
    for f, d in fam.items():
        for p in d["HUSB"] + d["WIFE"]:
            fams_of.setdefault(p, []).append(f)
    desc, spouses, keep_fam = {root}, set(), set()
    queue = [root]
    while queue:
        p = queue.pop(0)
        for f in fams_of.get(p, []):
            keep_fam.add(f)
            spouses.update(x for x in fam[f]["HUSB"] + fam[f]["WIFE"] if x != p)
            for c in fam[f]["CHIL"]:
                if c not in desc:
                    desc.add(c)
                    queue.append(c)
    spouses -= desc
    keep_ind = desc | (spouses if partneri else set())

    def filt(lines):
        res, skip = [], False
        for l in lines:
            lev = int(l.split(" ", 1)[0]) if l[:1].isdigit() else 9
            if skip and lev >= 2:
                continue
            skip = False
            m = re.match(r"^1 (FAMC|FAMS|ASSO|HUSB|WIFE|CHIL) (@[^@]+@)", l)
            if m:
                ref = m.group(2)
                ok = ref in keep_fam if m.group(1) in ("FAMC", "FAMS") else ref in keep_ind
                if not ok:
                    skip = True
                    continue
            res.append(l)
        return res

    kept = {}
    for k in order:
        typ, lines = recs[k]
        if (typ == "INDI" and k in keep_ind) or (typ == "FAM" and k in keep_fam) or typ == "SUBM":
            kept[k] = filt(lines)
    # další záznamy (SOUR, REPO, NOTE, OBJE…), na které se odkazuje
    todo = list(kept)
    while todo:
        k = todo.pop()
        for ref in re.findall(r"@[^@\s]+@", "\n".join(kept[k][1:])):
            if ref in recs and ref not in kept and recs[ref][0] not in ("INDI", "FAM"):
                kept[ref] = recs[ref][1]
                todo.append(ref)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(head) + "\n")
        for k in order:
            if k in kept:
                fh.write("\n".join(kept[k]) + "\n")
        fh.write("0 TRLR\n")
    n_src = sum(1 for k in kept if recs[k][0] not in ("INDI", "FAM", "SUBM"))
    print(f"{len(desc)} potomků včetně {root}, {len(keep_ind) - len(desc)} manželů/manželek, "
          f"{len(keep_fam)} rodin, {n_src} zdrojů a jiných záznamů -> {out}")


if __name__ == "__main__":
    main()
