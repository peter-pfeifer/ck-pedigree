# Správa repozitáře ck-pedigree

Vydání nové verze: zvedni číslo ve třech místech najednou – `.claude-plugin/plugin.json` (`version`),
`skills/ck-pedigree/VERZE` (podle něj Claude u uživatele pozná, že má aktualizovat projekt) a README na dvou místech – nahoře „Aktuální verze: X.Y.Z (vydána D. M. RRRR)“ a v požadavcích
„Stav k D. M. RRRR (verze X.Y.Z)“, vždy s číslem verze i datem vydání.
Do `CHANGELOG.md` přidej nahoru sekci `## X.Y.Z – D. M. RRRR` (Nové / Opravy / Návody, krátké odrážky pro uživatele,
čísla issues jako `#11`). Po commitu a pushi vytvoř tag a vydání na GitHubu s textem té sekce:
`awk '/^## X.Y.Z /{f=1;next} /^## /{f=0} f' CHANGELOG.md > /tmp/notes.md && gh release create vX.Y.Z --repo peter-pfeifer/ck-pedigree --target main --title "X.Y.Z" --notes-file /tmp/notes.md`.
**Vždy s `--repo peter-pfeifer/ck-pedigree`** – repozitár má aj remote `upstream` a `gh` bez predvoleného repozitára
siahne na pôvodný skill (29. 11. 2026 tak 0.13.0 najprv zlyhala s klamlivou hláškou o „workflow scope“).
Mění-li se formát mezi `tools/` a `template/web/`, otestuj i aktualizaci projektu založeného předchozí verzí
(`novy_projekt.py` na stejnou složku, `npm install`, `npm run data`, `npm run build`).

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
