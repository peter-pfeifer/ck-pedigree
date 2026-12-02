# Rodinný web – stavba, nastavení, zveřejnění

Web je statický (Astro + vyhledávání Pagefind), data bere z `data/` přes `tools/export_web.py`.
Stránky: úvod (lákadlo, statistiky, zajímavosti, mapa, rody, vějíř), příběh, zajímavosti, rody, stránka rodu,
mapa (OpenStreetMap), vějíř přes celou obrazovku s hledáním, seznam předků, zápisy (s výřezem, rámečkem, přepisem
a překladem), stránka osoby, rodiny, „Co hledáme“, výzkumný deník, hledání.

## Příkazy (ve složce `web/`)
| příkaz | co dělá |
|---|---|
| `npm install` | jednou na začátku (stáhne knihovny, ~1 minuta) |
| `npm run data` | převede data do webu (vždy po změně dat; `scripts/data.mjs` si sám najde funkční Python 3) |
| `npm run build` | sestaví web do `dist/` |
| `npm run nahled` | data + build + náhled na http://localhost:4321 (Ctrl+C ukončí) |
| `npm run dev` | vývojový režim při úpravách vzhledu |
| `npm run nasadit-cloudflare` | data + build + nahrání na Cloudflare (výchozí) + kontrola |
| `npm run nasadit` | data + build + nahrání na Netlify + kontrola |
| `npm run overit` | kontrola nasazeného webu bez přihlášení (rodinná otázka × ochrana týmu Netlify / stránka Cloudflare) |

Náhled spouštěj na pozadí a uživateli pošli odkaz. Vzhled si ověř sám (snímek obrazovky přes prohlížeč, je-li k dispozici).

## `data/web.json`
```json
{
 "nazev": "Rodokmen Novákových",
 "popis": "Popis pro vyhledávače a sdílení (web je ale noindex).",
 "zapati": "Dohledáno v digitalizovaných matrikách SOA Zámrsk (portál ARON)",
 "kontakt": {"jmeno": "Petrovi", "email": "petr@example.cz"},
 "prihlaseni": {"uvod": "Tenhle web je jen pro rodinu.", "otazka": "Jak se jmenoval pes u babičky v Holicích?", "odpoved": "Alík"},
 "uvod": {"nadpis": "Lákavý nadpis", "odstavce": ["2–3 věty, které chytí"], "foto": "klic_obrazku_ve_vyrezech", "foto_popis": "…"},
 "pribeh": {"menu": "Příběh Nováků", "rod": 8, "tlacitko": "Přečíst příběh Nováků"},
 "zajimavosti_na_uvodu": [{"nadpis": "Nejstarší předek", "text": "Kovář Jan, asi 1825."}]
}
```
- **Viac prijatých odpovedí (ck-pedigree):** `"odpoved": ["Alík", "Alik", "pes Alík"]` – stačí ktorákoľvek (porovnáva sa bez
  diakritiky a veľkých písmen, duplicity zmiznú). Platí pre nginx, Netlify, Cloudflare aj `.htaccess`.
- `kontakt.jmeno` je ve 3. pádě („Napište Petrovi na …“).
- **Přihlášení:** otázka, na kterou zná odpověď jen rodina (ne snadno dohledatelná na sociálních sítích).
  Odpověď se porovnává bez diakritiky a velkých písmen a musí obsahovat písmena nebo číslice z latinky (azbuka
  a samotné symboly nejdou). Na serveru i v cookie prohlížeče je jen její otisk (SHA-256),
  samotná odpověď se nikam neukládá. Krátkou nebo běžnou odpověď (jméno, obec) ale jde z otisku uhádnout zkoušením,
  proto ať ji uživatel nepoužívá jako heslo jinde. Bez odpovědi nasazení (`npm run nasadit-cloudflare`, `nasadit`, `deploy-caprover`)
  skončí chybou; otevřený web jen výslovně přes `"otevreny": true` v `prihlaseni`.
  Je to lehká ochrana proti náhodným návštěvníkům, ne bankovní zabezpečení – citlivé věci na web nepatří.
- `uvod.foto` = klíč obrázku ve `vyrezy/` (ulož přes `vyrez.py`).
- `pribeh`: `menu` a `tlacitko` pojmenuj podle hlavního rodu („Příběh Novákových“), `rod` = číslo rodu (8–15).
  Bez vyplněného `uvod` ukáže úvodní stránka aspoň název a `lead` příběhu. Viz `pribehy.md`.
- Šablona `web.json` je prázdná – název nastav hned, jak znáš příjmení výchozí osoby (`kontrola.py` hlásí zbytky ukázky).
- `citlive_schvaleno`: seznam úryvků textu, které uživatel na webu schválil (např. `["oběsil se ve stodole"]`) –
  `kontrola.py` je pak nehlásí jako `CITLIVÉ`. Úryvek musí obsahovat hlášené slovo; když se text změní, hlásí se znovu.

## Zveřejnění na Cloudflare (výchozí, zdarma)
Nasazování i přenos jsou zdarma bez limitu; brána běží před každým souborem a to se počítá do 100 000 požadavků denně
(stránka webu je asi 20–40 požadavků → tisíce zobrazení denně; po vyčerpání vrací web do půlnoci UTC chybu 429).
1. **Účet:** nemá-li uživatel účet Cloudflare, ať si ho **nejdřív** založí na dash.cloudflare.com (zdarma, stačí e-mail)
   a potvrdí e-mail z pošty – registrace se do dvou minut přihlášení nevejde. Až je v dashboardu přihlášený, pokračuj.
2. **Přihlášení:** spusť sám na pozadí `cd web && npx -y wrangler@4 login` – otevře prohlížeč. Řekni uživateli:
   „Otevře se stránka Cloudflare – klikni na **Allow**, máš na to asi 2 minuty.“ Ověření: `npx -y wrangler@4 whoami`.
   - **„Application authorization failed / Authentication error, please login“:** prohlížeč není u Cloudflare přihlášený
     (typicky hned po registraci, nebo jiné okno/anonymní okno). „Retry authorization“ nepomůže, když login mezitím
     vypršel. Ať se uživatel v tom prohlížeči přihlásí na dash.cloudflare.com, pak spusť `wrangler login` znovu
     (nový odkaz). Odkaz bez otevření prohlížeče: `npx -y wrangler@4 login --browser=false`.
   - „Timed out waiting for authorization code“ = vypršely 2 minuty, spusť login znovu.
3. **Adresa webu:** web poběží na `https://rodokmen.<název>.workers.dev` (`rodokmen` = název webu na účtu, `<název>` =
   subdoména účtu). Vymysli 2–3 názvy podle rodu (malá písmena
   bez diakritiky, pomlčky: `novakovi`, `novakovi-holice`, `rod-novaku`), ověř je
   `cd web && node scripts/nasadit_cloudflare.mjs --volno novakovi novakovi-holice rod-novaku` (ptá se DNS Cloudflare,
   adresu tím „nevyplašíš“) a uživateli nabídni jen volné. Vybraný zapiš do `data/web.json` jako
   `"cloudflare": {"nazev": "novakovi"}`. Název je subdoména celého účtu Cloudflare (založí se při prvním nasazení,
   změnit jde jen v administraci); kdyby byl přece obsazený, nasazení zkusí variantu s číslem a řekne ji.
   **Má-li uživatel účet Cloudflare už dřív**, použije se jeho stávající subdoména a název z `web.json` se nepoužije –
   adresu pak řekne až nasazení. Subdoména je na účtu jen jedna a přes API ji změnit nejde (jen v administraci).
   **Druhý rodokmen na stejném účtu** potřebuje jiný název webu, jinak by první web přepsal: zeptej se na něj (např.
   `rodokmen-dvorakovi`), zapiš `"cloudflare": {"web": "rodokmen-dvorakovi"}` a ukaž celou adresu
   `https://rodokmen-dvorakovi.<subdoména>.workers.dev`. Nasazení to samo hlídá: když web s tím názvem na účtu už je
   a z téhle složky se ještě nenasazoval, skončí s radou (tentýž projekt z jiného počítače: `node scripts/nasadit_cloudflare.mjs --prepsat`).
4. **Nasazení:** `cd web && npm run nasadit-cloudflare` (spusť sám). Vypíše adresu a sám spustí kontrolu
   `scripts/overit.mjs`. U nové adresy kontrola počká, až se rozšíří (pár minut); když ji počítač ještě nezná, řekne to
   a skončí bez chyby – pak ověř později `npm run overit`. Do té doby adresu v prohlížeči neotvírej: počítač nebo
   router by si zapamatoval, že neexistuje, a až 30 minut by ji neviděl (jinde, třeba v telefonu na mobilních datech,
   web už jede). Řekni to uživateli, ať se nelekne.
5. Ověř i sám v anonymním okně: rodinná otázka, po správné odpovědi web.
   Bránu (`web/cloudflare/worker.js`) a `web/wrangler.jsonc` vyrábí export – ručně neupravovat. Brána musí běžet
   před každým souborem (`run_worker_first`), jinak by šly stránky a fotky stáhnout bez přihlášení.
Další aktualizace = jen `npm run nasadit-cloudflare`.

**Pasti:**
- „You need to verify your email address to use Workers“ (403) u nového účtu: Cloudflare chce ověřený e-mail – ověření
  v dashboardu (pruh nahoře / My Profile), potvrdit odkaz v poště, nasadit znovu (subdoména už zůstane založená).
- Safari s blokátorem obsahu ukáže místo ověřovací stránky Cloudflare prázdnou stránku 403 – zkus jiný prohlížeč
  (kontrola to pozná).
- Nepoužívej `wrangler pages project create/deploy` ani „Import a repository“ v administraci – založí jiný typ projektu,
  případně sám přepíše `astro.config`/`package.json`. Nasazuj jen přes `npm run nasadit-cloudflare`.
- V cloudovém prostředí (claude.ai), kde se přihlášení přes prohlížeč nevrátí do terminálu, použij Netlify (`login --request`).

## Zveřejnění na Netlify (druhá možnost)
Pro uživatele, kteří už web na Netlify mají. Bezplatný účet vystačí jen na asi 20 nasazení měsíčně (viz kredity níže).
1. Uživatel si založí účet na netlify.com (stačí přihlášení přes Google/GitHub) – udělá sám.
2. Přihlášení CLI (otevře prohlížeč) – dej uživateli: `! cd web && npx -y netlify-cli@latest login`.
   Když `!` nejde (cloudové prostředí): `npx -y netlify-cli@latest login --request "Rodokmen"` vypíše odkaz a číslo
   lístku – uživatel odkaz otevře a schválí, pak `npx -y netlify-cli@latest login --check <lístek>`.
3. Založení webu a propojení složky (interaktivní, jednou) – dej uživateli:
   `! cd web && npx -y netlify-cli@latest sites:create` (zvolí tým a název → adresa `https://<název>.netlify.app`),
   případně `npx netlify-cli link`, pokud web už existuje. Je-li uživatel už přihlášený, jde web založit i bez dotazů
   (můžeš spustit sám): `cd web && npx -y netlify-cli@latest sites:create --name <název> --account-slug <tým>`.
   **Windows:** když `!` běží ve Windows PowerShellu 5.1 (`&&` tam nefunguje a `npx` blokuje Execution Policy), ať uživatel
   otevře PowerShell 7 nebo Příkazový řádek, přejde do složky `web` a spustí `npx -y netlify-cli@latest login` (a `sites:create`).
   **Nový web bývá „Private“ (ochrana týmu)** – rodina by místo rodinné otázky viděla přihlášení k Netlify a majitel to
   nepozná (je přihlášený). Řekni to uživateli předem; kontrola po nasazení (krok 4) ji pozná. Vypni ji se souhlasem uživatele:
   `npx -y netlify-cli@latest api updateSite --data '{"site_id":"<siteId z web/.netlify/state.json>","body":{"sso_login":false}}'`
   (v administraci: Project configuration → Access & security → Visitor access → Project visibility → Edit visibility → Public).
4. Nasazení: `cd web && npm run nasadit` (můžeš spustit sám; vypíše adresu webu). Na konci se sama spustí kontrola
   `scripts/overit.mjs` (ručně `npm run overit`): otevře web bez přihlášení a pozná rodinnou otázku, ochranu týmu Netlify
   (vypíše, jak ji vypnout) i web bez brány. Skončí-li chybou, oprav to a spusť `npm run overit` znovu.
5. Ověř i sám: otevři adresu **v anonymním okně** → rodinná otázka, po správné odpovědi web.
   Přihlášení zajišťuje Netlify Edge Function `web/netlify/edge-functions/brana.js` (generuje ji export).
Další aktualizace = jen `npm run nasadit`. Vlastní doménu lze nastavit v administraci Netlify.

**Kredity Netlify (bezplatný účet):** 300 kreditů měsíčně, nepřevádějí se. Každé nasazení stojí 15 (nepovedené nic),
1 GB přenosu 20 → asi 20 nasazení měsíčně, nebo méně, když rodina stahuje velké výřezy ze `zdroje/`. Po vyčerpání
Netlify nasazování pozastaví a `npm run nasadit` skončí „Forbidden“ – to jsou vyčerpané kredity, ne chyba webu
(stav kreditů je v administraci Netlify). Proto nasazuj na pokyn uživatele nebo jednou na konci sezení, mezitím jen
náhled. Řekni to uživateli hned při prvním zveřejnění.

**Pozor:** „Netlify Drop“ (přetažení složky v prohlížeči) neumí Edge Functions → web by byl bez přihlášení. Nepoužívat.

## Náhled v Claude desktop
Projekt má `.claude/launch.json` – náhled webu v Claude desktop spustí `npm --prefix web run dev` (port 4321). Data se
předtím musí vyexportovat (`cd web && npm run data`). Když náhled nenaběhne (třeba na Windows, kde je `npm` jako `npm.cmd`),
zkus v `launch.json` `"runtimeExecutable": "node"` a `"runtimeArgs": ["web/node_modules/astro/bin/astro.mjs", "dev", "--root", "web"]`
(Astro 7 má spouštěč `astro.mjs`, ne `astro.js`). Server běží jen na tomto počítači – nepřidávej `--host`.

## Vlastní server (pokročilé)
- Docker: `web/Dockerfile` (build Astro → nginx s `nginx.conf` z `nginx.sablona.conf`). Před buildem image vždy `npm run data`.
  Bez Node.js na počítači: `python3 -I tools/export_web.py --nasazeni`, pak `docker build` ve `web/` (Astro se sestaví v image).
- Přestavba nechává na disku starý image bez tagu (stovky MB). Po `docker build` smaž jen starý image tohoto webu:
  ```
  OLD=$(docker images -q rodokmen-web:latest); docker build -t rodokmen-web .
  docker rm -f rodokmen-web; docker run -d --name rodokmen-web --restart unless-stopped -p 8080:80 rodokmen-web
  [ -n "$OLD" ] && [ "$OLD" != "$(docker images -q rodokmen-web:latest)" ] && docker image rm "$OLD"
  ```
  `docker system/image/builder prune` nepoužívej – platí pro celý server a smaže i věci jiných projektů.
- Web počítá s během v kořeni domény (odkazy, cookie přihlášení i hledání od `/`) – za reverse proxy mu dej
  subdoménu (`rodokmen.server.cz`), ne podadresář (`server.cz/rodokmen/`).
- **Jen přes https** (reverse proxy s Let's Encrypt, DSM, CapRover to umí): přihlašovací stránka počítá otisk odpovědi
  v prohlížeči a ten to přes obyčejné http (mimo localhost) nedovolí – přihlášení by nefungovalo.
- CapRover: `npm run deploy-caprover` (vyžaduje nainstalovaný a přihlášený `caprover` CLI).

## Vlastný hosting cez FTP/SFTP (ck-pedigree)
Pre používateľa, ktorý má vlastnú doménu alebo subdoménu u bežného webhostingu (Apache) a prístup cez SFTP, FTPS
alebo FTP. Web sa nahrá príkazom `npm run nasadit-ftp` (ve složce `web/`): export s `--nasazeni`, build
a `tools/nasadit_ftp.py`.

**Predpoklady na hostingu** (over s používateľom, prípadne v administrácii hostingu):
- **Apache s `.htaccess`** (mod_rewrite, AllowOverride) – rodinnú otázku stráži `web/dist/.htaccess`, ktorý export
  vyrobí zo šablóny `web/htaccess.sablona`, keď je v `web.json` nastavená odpoveď (staršie projekty šablónu dostanú
  aktualizáciou projektu). Bez neho by bol web verejný.
- **HTTPS** na doméne (zvyčajne Let's Encrypt v administrácii) – prihlasovacia stránka funguje len cez https.
- Web v **koreni domény alebo subdomény** (`rodokmen.domena.sk`), nie v podpriečinku (`domena.sk/rodokmen/`).

**Prístupové údaje** zapíše používateľ sám do súboru `.env` v koreni projektu (je v `.gitignore`). **Claude súbor
`.env` nečíta, nevypisuje ani nevypĺňa** – dá používateľovi len vzor:
```
FTP_PROTOKOL=sftp
FTP_HOST=sftp.hosting.sk
FTP_PORT=22
FTP_USER=meno
FTP_PASSWORD="heslo"
FTP_DIR=/cesta/k/priecinku/webu
WEB_URL=https://rodokmen.domena.sk
```
| Premenná | Význam |
|---|---|
| `FTP_HOST`, `FTP_USER`, `FTP_PASSWORD` | povinné (heslo netreba pri `SFTP_KEY`) |
| `FTP_PROTOKOL` | `sftp` / `ftps` / `ftp`; bez neho SFTP, keď je port 22 alebo sú v súbore premenné `SFTP_…`, inak FTPS |
| `FTP_PORT` | predvolený 22 (SFTP), inak 21 |
| `FTP_DIR` | priečinok webu na serveri; bez neho priečinok po prihlásení (nástroj ho vypíše – podľa toho sa doplní) |
| `WEB_URL` | adresa webu – po nahratí nástroj overí, že ho chráni rodinná otázka |
| `SFTP_KEY`, `SFTP_KEY_HESLO` | prihlásenie SSH kľúčom namiesto hesla |
| `FTP_TLS`, `FTP_TLS_OVERENIE`, `FTP_TLS12` | len FTP/FTPS: `FTP_TLS=0` = nešifrované FTP (len keď inak nejde), ďalšie pri problémoch s certifikátom alebo chybou 522 |

Iné názvy, ktoré nástroj tiež pozná: `SFTP_HOST`, `SFTP_USER`, `SFTP_PASSWORD`, `SFTP_DIR`, `SFTP_PORT`, `FTP_SERVER`,
`FTP_USERNAME`, `FTP_LOGIN`, `FTP_PASS`, `FTP_PWD`, `FTP_PATH`, `FTP_REMOTE_DIR`, `SSH_KEY`. Keď niečo chýba,
nástroj vypíše len **názvy** kľúčov, ktoré našiel (nikdy hodnoty).

**Prvé nahratie cez SFTP:** nástroj kľúč servera ešte nepozná – vypíše jeho odtlačok (`ssh-ed25519 SHA256:…`)
a skončí. Používateľ ho porovná s údajom hostingu (alebo sa ho opýta) a až potom spustí
`npm run nasadit-ftp -- --prijmi-kluc`. **Claude odtlačok nikdy nepotvrdzuje sám** – je to ochrana pred podvrhnutým
serverom, ktorému by inak poslal heslo. Kľúč sa uloží do `web/.sftp_known_hosts`; keď sa neskôr zmení, nástroj
zastaví a nič nepošle. Knižnicu paramiko (SFTP) si nástroj pri prvom použití sám nainštaluje do `.venv-nasadenie`.

**Čo nástroj robí:** nahrá len súbory zmenené od posledného nahratia (záznam `web/.ftp_stav.json`), zmaže len súbory,
ktoré tam predtým nahral sám (cudzie súbory na serveri nechá), `.htaccess` a prihlasovaciu stránku nahrá ako prvé,
každý súbor pod dočasným menom a potom ho premenuje, pri výpadku sa pripojí znova a po prerušení pokračuje.
Pred nahratím odmietne web bez `.htaccess` s rodinnou otázkou. Na konci (s `WEB_URL`) overí, že úvodná stránka aj
obrázok bez prihlásenia vracajú rodinnú otázku (401); ak nie, skončí kódom 2 s varovaním **„web je VEREJNÝ“** –
vtedy web zo servera zmazať a vyriešiť s hostingom `.htaccess`.

**Kontrola zvonka** (aj neskôr, aj na inom hostingu): `npm run overit -- --url https://rodokmen.domena.sk` – otvorí web
bez prihlásenia ako cudzí návštevník a povie, či ho chráni rodinná otázka.

**Prepínače:** `--skusobne` (nič nenahrá, len vypíše plán; `.env` nečíta – to smie Claude spustiť kedykoľvek),
`--vsetko` (nahrá všetko znova), `--nemazat`, `--bez-overenia`, `--url ADRESA`, `--prijmi-kluc`. Skúšobný beh
ručne: `python3 -I tools/slusne.py tools/nasadit_ftp.py --skusobne` (hlídač sítě priame spustenie nástroja so sieťou
zamietne). Nasadenie len so súhlasom používateľa, ako pri Cloudflare a Netlify.

**Časté chyby:** „Server odmietol prihlásenie“ → meno/heslo v `.env`; „Certifikát … sa nedá overiť“ → na Macu
„Install Certificates.command“ z priečinka Pythonu, alebo názov servera z certifikátu; „nepodporuje šifrované FTPS“
→ skúsiť `FTP_PROTOKOL=sftp` (port 22); chyba 522/425 pri prenose → `FTP_TLS12=1`; „Priečinok FTP_DIR … neexistuje“
→ opraviť cestu podľa priečinka, ktorý nástroj vypísal po pripojení.

## Náhľad z iného počítača (ck-pedigree)
Náhľad (`npm run preview -- --host`) z iného počítača v domácej sieti alebo cez Tailscale/VM: Vite odmietne cudzí názov
stroja („Blocked request. This host … is not allowed“). V `web/astro.config.mjs` odkomentuj blok `vite` a doplň názov
stroja (napr. `'pocitac-v-obyvacke'`, `'.ts.net'`); cez IP adresu to ide aj bez úpravy. Na verejnú sieť náhľad nepúšťaj.

## Stránka osoby a texty na webe (ck-pedigree)
- **Hore** sú len dátum a miesto narodenia (krstu), sobášov a úmrtia (pohrebu) – vyberie ich `tools/vitalne.py` z faktov `f`
  (značky `*`, `×`, `†` a slová ako „pokřtěn“, „zemřel“); zvyšok faktov a plné znenie skrátených riadkov idú do rozbaľovacej
  časti **„Podrobnosti ze zápisů“**. Kontrola: `python3 -I tools/vitalne.py` vypíše hornú časť všetkých osôb; chybný
  odhad oprav poľom `hore=[…]` pri osobe (`reference/data.md`). Po zápise nových osôb ho spusti.
- **`souhrn`** (krátky text pre rodinu) je hore pod údajmi; bez neho sa ukáže poznámka (`note`, aj ako oddiely s nadpismi).
  Každá osoba okrem žijúcich má mať `souhrn` – napíš ho po zápise a aktualizuj pri nových zisteniach.
- **`cz`** a **`varianty`** sa ukážu pod menom („česky: …“, „v zápisech též: …“).
- **Čistenie textov:** do dát smieš písať pracovné poznámky („čteno mnou 3. 4. 2026“, „deník #12“, „OPRAVA …:“, „(8)“ –
  číslo osoby, „prob“), web ich nezobrazí – `tools/cisty_text.py` ich pri exporte odstráni zo súhrnov, faktov, poznámok,
  textov bočných príbuzných, hypotéz a otvorených otázok (prepisy čistí len opatrne, latinský text nemení). Kontrola:
  `python3 -I tools/cisty_text.py 8` (pôvodný a vyčistený text). Novú značku, ktorá na webe ostala, doplň do nástroja.
- **Popis rodu** v `LINES` môže mať viac odsekov oddelených prázdnym riadkom: prvý je úvod, ďalšie sa ukážu pod ním.
- **„Podrobnosti ze zápisů“** a **„Historické udalosti“** sú zbalené sekcie s nadpisom a krátkym súhrnom
  (počet údajov, roky života a počet udalostí) – spoločný štýl `.sekcia` v `global.css`.

## Historické udalosti na stránke osoby (ck-pedigree)
Pod textom o osobe je zbalená sekcia **„Historické udalosti“**: čo sa dialo vo svete a v Európe počas jej života, pri
každej udalosti vek osoby, medzi udalosťami jej narodenie, sobáše, úmrtie a narodenie **dieťaťa v línii** (odkaz na jeho
stránku; ostatné deti nie). Pri narodení dieťaťa, sobáši, úmrtí a pohrebe je vek osoby (pri vlastnom narodení a krste
nie); keď je známy celý dátum narodenia aj udalosti, vek je presný, inak podľa rokov („asi“ pri odhadnutom narodení).
Hneď vidno hlavné udalosti, políčko „zobraziť aj podrobnejšie“ pridá ostatné (čisto CSS).
- **Zdroj:** jeden súbor `data/historicke_udalosti.md` – nový projekt ho dostane zo šablóny (≈ 230 udalostí sveta
  a strednej Európy 1500–2026, po slovensky), starší projekt pri aktualizácii, ak ho ešte nemá (vlastný sa neprepíše).
  Bez súboru sa sekcia nezobrazí.
- **Formát:** jedna Markdown tabuľka `| ID | Od | Do | Udalosť | Dôležitosť | Krajiny | Kategória | Popis |` (stĺpce sa
  čítajú podľa názvu). **Dôležitosť** `1` = hlavná (vidno hneď), `2` = podrobnejšia. **Krajiny** = kódy `CZ, SK, HU, AT,
  DE, PR, SN, BY, PL, EU`; udalosť s kódmi uvidí len osoba, ktorá žila v niektorej z krajín (krajina miesta z
  `data/mista.json`, miesto bez krajiny podľa najbližšieho miesta do 60 km; Slovensko do roku 1920 platí aj ako HU);
  prázdne alebo `EU` = každý.
- **Pridať / zmazať / upraviť:** riadok v tabuľke; nové `ID` doplní `python3 -I tools/udalosti.py id --zapis`. Potom
  `python3 -I tools/po_zmene.py` – chybný riadok (bez roku, bez dôležitosti, opakované ID) sa na web nedostane a
  `udalosti.py kontrola` ho vypíše (aj možnú duplicitu: rovnaký rok a podobný názov). ID existujúcej udalosti nemeň.
- **Roky života:** z poľa `y` a hornej časti stránky (`*`, `×`, `†`). Chýbajúci rok narodenia sa odhadne podľa
  **najstaršieho dieťaťa v línii** – matka 20, otec 30 rokov pred jeho narodením (má prednosť pred úmrtím, aby rodič,
  ktorý zomrel krátko po narodení dieťaťa, nevyšiel pri ňom 70-ročný); sobáš − 25 a najstaršia zmienka − 25 („1785“ v `y`
  je zmienka, nie narodenie) sú hranica, odhad nikdy nevyjde neskôr. Bez dieťaťa najskorší z odhadov úmrtie − 80, sobáš
  − 25, zmienka − 25. Chýbajúci rok úmrtia = 80 rokov života; „† před 1743“ = horná hranica; žijúca osoba (`note` začína
  „Žij…“) do dnešného roka. Odhad stránka vždy povie („Rok narodenia odhadujeme asi 20 rokov pred narodením syna …“,
  „Rok úmrtia nepoznáme, rátame s 80 rokmi života.“). Osoba bez akéhokoľvek roku sekciu nemá.
- **Kontrola pred zverejnením:** `python3 -I tools/udalosti.py osoba <číslo|slug>` vypíše, čo osoba uvidí a prečo práve
  tieto roky. Na stránke je aj veta, že udalosť v zozname neznamená, že osobu osobne zasiahla.
- **Technicky:** `npm run data` po exporte spustí `tools/udalosti.py web` → `web/src/generated/udalosti.json`;
  vykresľuje `web/src/components/HistorickeUdalosti.astro`. Texty sekcie sú po slovensky – pri preklade webu ich
  uprav v súčasti a v `udalosti.py` (odhad rokov, vek).

## Úpravy vzhledu
Styly `web/src/styles/global.css` (barvy v `:root`), rozložení `web/src/layouts/Base.astro`, stránky `web/src/pages/`.
Barvy rodů jsou v `tools/export_web.py` (`LINE_COLORS`) a `tools/fan_chart.py` (`BASE`). Upravuj jen na přání uživatele
a po úpravě zkontroluj web na mobilu i počítači.

## Vějíř jako plakát
`python3 -I tools/fan_chart.py vystupy/` → SVG a HTML (a PNG, je-li nainstalovaný Google Chrome, na Windows i Microsoft Edge) k tisku.

## Aktualizace staršího projektu
Znovu spusť `python3 -I SKILL_DIR/tools/novy_projekt.py <složka projektu>`. Data (`data/`, výřezy) zůstanou. Projekt má
v `.skill_sablona/` kopii šablony `web/` a `tools/`, ze které vznikl (commitovat s projektem), a skript podle ní rozhodne
o každém souboru a vypíše seznam:
- **Přepsáno**: soubor projekt neupravoval, nahradila ho nová verze.
- **Ponecháno**: vlastní úprava, šablona se nezměnila.
- **Sloučeno**: změnila se úprava i šablona, každá jinde; `git merge-file` je spojil. Ověř, že soubor dává smysl.
- **Ke kontrole**: úprava i šablona změnily stejná místa, chybí `git`, soubor přidal projekt i nová šablona, nebo ho
  projekt smazal a šablona změnila. Soubor zůstal, jak byl; nová verze je v `pracovni/zaloha_<datum>/nova_sablona/`
  (u konfliktu sloučení, kdy je `git`, vedle i návrh se značkami `<<<<<<<` jako `.konflikt`). Převezmi změny šablony
  ručně a pak spusť `python3 -I SKILL_DIR/tools/novy_projekt.py <složka projektu> --vyreseno web/src/…` (volbu lze
  opakovat). Jako základ uloží přesně ten návrh, který je v záloze (zapamatovaný v `.skill_sablona/cekajici.json`),
  takže pozdější změny šablony přijdou při další aktualizaci; soubor v projektu nezmění. Bez záznamu uloží aktuální
  verzi šablony a řekne to. Do té doby se soubor hlásí při každé aktualizaci. Do ke kontrole patří i složka na místě
  souboru (nebo naopak) a na Windows a macOS cesty, které se liší jen velikostí písmen; ty skript nezmění.
- **Smazáno v projektu**: soubor projekt smazal a šablona ho nezměnila, zůstane smazaný.
- **Šablona už nemá**: soubor zůstal (skript nic nemaže) a hlásí se při každé aktualizaci. Zkontroluj, jestli ho web
  ještě potřebuje; případně ho smaž ručně a spusť `--vyreseno` s jeho cestou.
- **Přepsáno, původní verze v záloze**: projekt ze starší verze bez `.skill_sablona/`. Upravené soubory nahradila nová
  verze a původní jsou v `pracovni/zaloha_<datum>/puvodni/`; vlastní úpravy z nich převezmi (porovnej soubory).

Odkaz (symlink, junction) ve `web/`, `tools/`, `.skill_sablona/` nebo `pracovni/`, který vede mimo projekt, a odkaz
nebo složku na místě zálohy skript odmítne s hláškou POZOR a soubory za nimi přeskočí (bez zálohy nic nepřepíše).

`web/package-lock.json` (mění ho `npm install`) se neslučuje: změnila-li ho šablona, vezme se nový a starý jde do zálohy.

**Po aktualizaci projdi výpis s uživatelem** (skript řeší jen mechanické případy):
1. **Ke kontrole:** porovnej, co změnila šablona (`.skill_sablona/<soubor>` proti `nova_sablona/<soubor>` v záloze)
   a co projekt (`.skill_sablona/<soubor>` proti souboru v projektu). Uživateli řekni jednou dvěma větami, co je nového
   a co je jeho úprava, navrhni sloučení a po souhlasu ho udělej a spusť `--vyreseno`.
2. **Přepsáno, původní verze v záloze:** porovnej `puvodni/<soubor>` s novou verzí. Jsou-li v ní vlastní úpravy
   (ne jen starší stav šablony), nabídni jejich převzetí do nové verze.
3. **Sloučeno:** prohlédni výsledek (`git diff`), jestli dává smysl.
4. Ve `web/` `npm install`, `npm run data` a `npm run build`, pak `python3 -I tools/kontrola.py`.
Starou šablonu přihlášení `export_web.py` odmítne s výzvou k aktualizaci.
