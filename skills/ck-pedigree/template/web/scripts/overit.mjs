// Kontrola po nasadení (`npm run nasadit` ju spúšťa na konci, ručne `node scripts/overit.mjs`):
// otvorí web bez prihlásenia ako cudzí návštevník a pozná, či ho chráni rodinná otázka.
// Nový web na Netlify býva „Private“ (ochrana tímu) – rodina potom namiesto otázky vidí prihlásenie k Netlify
// a majiteľ si to nevšimne, lebo je v Netlify prihlásený.
// Okrem úvodnej stránky skúsi aj jednu podstránku a jeden obrázok z dist/ – brána musí strážiť celý web.
// Kódy: 0 = overené, 1 = chyba, 3 = neoverené (adresa sa nedá zistiť alebo ešte nejde) – nahratie mohlo prebehnúť.
// Adresu a stav ochrany zistí cez netlify-cli (web prepojený v .netlify/state.json); --url <adresa> = len otvoriť adresu.
import { npxSync } from "./npx.mjs";
import { existsSync, readdirSync, readFileSync } from "node:fs";

const BRANA = /document\.cookie\s*=\s*'rodokmen=/;   // prihlasovacia stránka (prihlaseni.html z tools/export_web.py)
// export vyrobí bránu Netlify len s otázkou v nastavení; bránu Cloudflare vždy, pri otvorenom webe s OTEVRENY = true
const maBranu = existsSync("netlify/edge-functions/brana.js") ||
  (existsSync("cloudflare/worker.js") && !/OTEVRENY = true/.test(readFileSync("cloudflare/worker.js", "utf8")));
const a = process.argv.slice(2);
let url = a[a.indexOf("--url") + 1] && a.includes("--url") ? a[a.indexOf("--url") + 1] : null;
let siteId = null;

function konec(kod, ...radky) {
  console.log(radky.join("\n"));
  process.exit(kod);
}

function ochranaTymu() {
  const id = siteId || "<site_id z web/.netlify/state.json>";
  konec(1,
    "CHYBA: web chráni prihlásenie k Netlify (ochrana tímu, „Private“) – rodina namiesto rodinnej otázky uvidí prihlásenie k Netlify.",
    "Vypnutie (mení nastavenie účtu používateľa – najprv sa ho opýtaj):",
    `  npx -y netlify-cli@latest api updateSite --data '{"site_id":"${id}","body":{"sso_login":false}}'`,
    "  (Windows PowerShell/cmd: JSON v úvodzovkách \"…\" s \\\" vnútri.)",
    "Alebo v administrácii webu: Project configuration → Access & security → Visitor access → Project visibility →",
    "  Edit visibility → Public (Production aj Deploy Preview) → Save. Web potom chráni rodinná otázka.",
    "Potom znova: node scripts/overit.mjs");
}

if (!url && !existsSync(".netlify/state.json") && existsSync(".wrangler/adresa.txt")) {
  url = readFileSync(".wrangler/adresa.txt", "utf8").trim();   // uloží ju scripts/nasadit_cloudflare.mjs
}

if (!url) {
  try {
    siteId = JSON.parse(readFileSync(".netlify/state.json", "utf8")).siteId;
  } catch {}
  if (!siteId) {
    konec(3, "NEOVERENÉ – či web chráni rodinná otázka, neviem: priečinok nie je prepojený s webom na Netlify (.netlify/state.json).",
      "Otvor adresu webu v anonymnom okne – musí sa ukázať rodinná otázka.");
  }
  const r = npxSync(["-y", "netlify-cli@latest", "api", "getSite", "--data", JSON.stringify({ site_id: siteId })],
    { encoding: "utf8" });
  let site = null;
  try {
    site = JSON.parse(r.stdout.slice(r.stdout.indexOf("{")));
  } catch {}
  if (!site) {
    konec(3, "NEOVERENÉ – či web chráni rodinná otázka, neviem: údaje o webe z Netlify sa nedajú načítať (netlify-cli api getSite).",
      "Otvor adresu webu v anonymnom okne – musí sa ukázať rodinná otázka.");
  }
  if (site.sso_login) ochranaTymu();
  url = site.ssl_url || site.url;
}

// Nová subdoména workers.dev sa šíri niekoľko minút. Keby sa počítač opýtal príliš skoro, zapamätá si
// „neexistuje“ a web potom chvíľu nevidí – preto najprv čakáme cez DNS Cloudflare (DoH), nie cez počítač.
async function cekejNaDns(host) {
  for (let i = 0; i < 36; i++) {
    try {
      const r = await fetch(`https://cloudflare-dns.com/dns-query?name=${host}&type=A`, { headers: { accept: "application/dns-json" } });
      if ((await r.json()).Answer?.length) return true;
    } catch {}
    if (i === 0) console.log("Čakám, kým sa nová adresa rozšíri (môže trvať pár minút)…");
    await new Promise((ok) => setTimeout(ok, 5000));
  }
  return false;
}
const host = new URL(url).hostname;
if (host.endsWith(".workers.dev") && !(await cekejNaDns(host))) {
  konec(3, `NEOVERENÉ: adresa ${url} sa ešte šíri. Za pár minút ju otvor v anonymnom okne alebo spusti: npm run overit`);
}

// Čo z webu skúsiť okrem úvodnej stránky: podstránka a obrázok, ktoré naozaj sú v zostavenom webe (dist/).
function vzorky() {
  const prvy = (dir, ok) => {
    try {
      return readdirSync(`dist/${dir}`).sort().find(ok);
    } catch {}
  };
  const von = [];
  const osoba = prvy("osoba", (f) => existsSync(`dist/osoba/${f}/index.html`));
  if (osoba) von.push({ popis: "podstránka", cesta: `osoba/${encodeURIComponent(osoba)}/` });
  else von.push({ popis: "podstránka", cesta: "zapisy/" });   // bez dist/ (kontrola z iného priečinka)
  for (const dir of ["img", "zdroje"]) {
    const f = prvy(dir, (x) => /\.(jpe?g|png|webp)$/i.test(x));
    if (f) {
      von.push({ popis: "obrázok", cesta: `${dir}/${encodeURIComponent(f)}`, obrazok: true });
      break;
    }
  }
  return von;
}

// Skúsi vzorky bez prihlásenia. brana = true: každá musí ukázať rodinnú otázku; false (otvorený web): každá sa musí načítať.
async function skusVnutro(brana) {
  const v = { verejne: [], neoverene: [], vporiadku: [] };
  if (!brana && !existsSync("dist/index.html")) return v;   // nie je s čím porovnať, čo má na webe byť
  const zaklad = new URL(url);
  zaklad.search = zaklad.hash = "";
  if (!zaklad.pathname.endsWith("/")) zaklad.pathname += "/";
  for (const { popis, cesta } of vzorky()) {
    let adresa = new URL(cesta, zaklad);
    try {
      let r;
      for (let skok = 0; skok < 4; skok++) {
        r = await fetch(adresa, { redirect: "manual", headers: { "cache-control": "no-cache" } });
        const dalej = r.status >= 300 && r.status < 400 && r.headers.get("location");
        if (!dalej || new URL(dalej, adresa).host !== zaklad.host) break;   // len po tom istom webe
        adresa = new URL(dalej, adresa);
      }
      const jeBrana = BRANA.test(await r.text());
      if (brana ? jeBrana : r.status === 200) v.vporiadku.push(popis);
      else if (brana && r.status === 200) v.verejne.push(`${popis} ${adresa}`);
      else v.neoverene.push(`${popis} ${adresa} (stav ${r.status})`);
    } catch (e) {
      v.neoverene.push(`${popis} ${adresa} (${e.cause?.code || e.message})`);
    }
  }
  return v;
}

let res, text;
for (let pokus = 0; pokus < 3; pokus++) {   // hneď po nasadení môže web pár sekúnd chýbať
  try {
    res = await fetch(url, { redirect: "manual", headers: { "cache-control": "no-cache" } });
    text = await res.text();
    if (res.status !== 404 || pokus === 2) break;
  } catch (e) {
    if (pokus === 2 && e.cause?.code === "ENOTFOUND" && host.endsWith(".workers.dev")) {
      konec(3, `NEOVERENÉ: web je nahratý, ale tento počítač adresu ${url} ešte nepozná (nová adresa sa šíri).`,
        "Počítač alebo router si „neexistuje“ môže pamätať až 30 minút. Potom ju otvor v anonymnom okne",
        "alebo spusti: npm run overit (hneď to ide napríklad v telefóne cez mobilné dáta).");
    }
    if (pokus === 2) konec(1, `CHYBA: web ${url} sa nedá otvoriť (${e.cause?.code || e.message}).`);
  }
  await new Promise((ok) => setTimeout(ok, 5000));
}

const kam = res.headers.get("location") || "";
if (BRANA.test(text)) {
  const { verejne, neoverene, vporiadku } = await skusVnutro(true);
  if (verejne.length) {
    konec(1, `CHYBA: úvodná stránka ${url} ukáže rodinnú otázku, ale bez prihlásenia sa dá otvoriť: ${verejne.join(", ")}.`,
      "Brána nestráži celý web – rodinné údaje môže vidieť ktokoľvek, kto pozná adresu. Povedz to hneď používateľovi.");
  }
  if (neoverene.length) {
    konec(3, `NEOVERENÉ: úvodná stránka ${url} ukáže rodinnú otázku, ale neviem to potvrdiť pre: ${neoverene.join(", ")}.`,
      "Otvor tieto adresy v anonymnom okne – musí sa ukázať rodinná otázka – alebo spusti: npm run overit");
  }
  konec(0, `V poriadku: ${url} bez prihlásenia ukáže rodinnú otázku (skúsené: úvodná stránka, ${vporiadku.join(", ")}).`,
    ...(vzorky().some((v) => v.obrazok) ? [] : ["Obrázok som neskúsil – v dist/ žiadny nie je."]));
}
if ((res.status >= 300 && res.status < 400 && /netlify\.com/.test(kam)) ||
    ((res.status === 401 || res.status === 403) && /netlify|login/i.test(text))) {
  ochranaTymu();
}
if (res.status === 429) {
  konec(1, `CHYBA: ${url} vrátil 429 – vyčerpaný denný limit Cloudflare zadarmo (100 000 požiadaviek, obnoví sa o polnoci UTC).`,
    "Brána web ďalej chráni, len sa teraz nikto nedostane dovnútra. Keby sa to opakovalo, zváž platený tarif alebo menšie výrezy.");
}
if ((res.status === 403 || res.status === 503) && /cf-chl|challenge-platform|Just a moment/i.test(text)) {
  konec(1, `CHYBA: ${url} ukázal overovaciu stránku Cloudflare (ochrana proti robotom), nie rodinnú otázku.`,
    "Otvor adresu v anonymnom okne prehliadača. Safari s blokátorom obsahu ju zobrazí ako prázdnu stránku 403 –",
    "skús iný prehliadač. Ak sa otázka v prehliadači ukáže, je web v poriadku.");
}
if (res.status === 200) {
  if (maBranu) {
    konec(1, `CHYBA: ${url} sa otvorí bez rodinnej otázky, hoci ju nastavenie webu má.`,
      "Brána sa nenasadila – nasadzuj len cez `npm run nasadit` / `npm run nasadit-cloudflare`, nie pretiahnutím priečinka (Netlify Drop).");
  }
  const { neoverene } = await skusVnutro(false);
  if (neoverene.length) {
    konec(1, `CHYBA: ${url} sa otvorí, ale nenačíta sa: ${neoverene.join(", ")} – web sa zrejme nenahral celý.`);
  }
  konec(0, `Pozor: ${url} je bez prihlásenia (v data/web.json nie je rodinná otázka) – vidí ho ktokoľvek.`);
}
konec(1, `CHYBA: ${url} vrátil neočakávanú odpoveď ${res.status}${kam ? " → " + kam : ""}. Otvor ho v anonymnom okne a skontroluj.`);
