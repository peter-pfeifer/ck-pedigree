# Správa repozitára ck-pedigree

Vydanie novej verzie: zvýš číslo na troch miestach naraz – `.claude-plugin/plugin.json` (`version`),
`skills/ck-pedigree/VERZE` (podľa neho Claude u používateľa pozná, že má aktualizovať projekt) a README na dvoch miestach – hore „Aktuálna verzia: X.Y.Z (vydaná D. M. RRRR)“ a v časti o modeloch
„Stav k D. M. RRRR (verzia X.Y.Z)“, vždy s číslom verzie aj dátumom vydania.
Do `CHANGELOG.md` pridaj navrch sekciu `## X.Y.Z – D. M. RRRR` (Nové / Opravy / Návody, krátke odrážky pre používateľa,
čísla issues ako `#11`). Po commite a pushi vytvor značku a vydanie na GitHube s textom tej sekcie:
`awk '/^## X.Y.Z /{f=1;next} /^## /{f=0} f' CHANGELOG.md > /tmp/notes.md && gh release create vX.Y.Z --repo peter-pfeifer/ck-pedigree --target main --title "X.Y.Z" --notes-file /tmp/notes.md`.
**Vždy s `--repo peter-pfeifer/ck-pedigree`** – repozitár má aj remote `upstream` a `gh` bez predvoleného repozitára
siahne na pôvodný skill (29. 11. 2026 tak 0.13.0 najprv zlyhala s klamlivou hláškou o „workflow scope“).
Ak sa mení formát medzi `tools/` a `template/web/`, otestuj aj aktualizáciu projektu založeného predchádzajúcou verziou
(`novy_projekt.py` na rovnaký priečinok, `npm install`, `npm run data`, `npm run build`).

## Vzťah k pôvodnému skillu rodokmen (upstream)
- `origin` = peter-pfeifer/ck-pedigree (verejný), `upstream` = sarsonj/rodokmen-skill.
- `main` = ck-pedigree (premenovaný skill + vlastné zlepšenia). Celý skill je po slovensky (rozhodnutie 4. 12. 2026; predtým pôvodné texty po česky).
- Zlepšenie pre pôvodného autora: nová vetva z `upstream/main` (bez premenovania, `skills/rodokmen`, po česky),
  malý pull request podľa témy – vytvoriť a poslať len so súhlasom Petra.
- Novinky od autora: `git fetch upstream && git merge upstream/main` (git premenovanie priečinka väčšinou zvládne;
  skontrolovať cesty `skills/rodokmen` → `skills/ck-pedigree`) a pustiť testy.
- Repozitár je verejný: nikdy necommitovať údaje o rodine, osobné údaje, prístupové údaje ani cesty z Petrovho počítača.

## Pravidlá vývoja ck-pedigree
- **Každú novú funkciu zdokumentovať** (pokyn Petra 29. 11. 2026): popis do dokumentácie skillu (SKILL.md
  a/alebo `reference/*.md` – kde ju Claude u používateľa hľadá) a záznam do `CHANGELOG.md` (sekcia nevydanej verzie).
- Ku každej funkcii test v `tests/<téma>/` (spúšťa sa z koreňa repozitára, cesta k `skills/ck-pedigree/tools` ako argument).
- Všetky texty po slovensky (aj pri úprave pôvodného českého textu ho prelož); technické názvy a doslovné nápisy
  archívov ostávajú; ImageMagick ostáva predvolený, Pillow je záloha (`tools/obrazky.py`).
