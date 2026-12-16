// Nahratie hotového webu (dist/) na Cloudflare – spúšťa ho `npm run nasadit-cloudflare` po exporte a builde.
// wrangler.jsonc a bránu cloudflare/worker.js vyrába tools/export_web.py. Po nahratí spustí kontrolu
// scripts/overit.mjs na adrese, ktorú wrangler vypíše (https://<web>.<subdoména>.workers.dev; web = cloudflare.web
// z data/web.json, predvolený „rodokmen“).
//
// Dva projekty na jednom účte: so súhlasným názvom webu by druhý prepísal prvý. Preto pred prvým nasadením z tohto
// priečinka (bez .wrangler/adresa.txt pre tento web) zistíme, či web s tým názvom na účte už nie je; ak áno,
// skončíme s radou. Vedomé prepísanie (ten istý projekt z iného počítača): `node scripts/nasadit_cloudflare.mjs --prepsat`.
//
// Subdoména workers.dev: nový účet ju nemá. Wrangler spustený z Claude ju zaregistruje sám, názov však berie
// z package.json (pri všetkých „rodokmen-web“ – obsadené). Preto ho spúšťame z priečinka .wrangler/subdomena,
// kde package.json nesie názov z data/web.json (cloudflare.nazev); ak je obsadený, skúsime ho s číslom.
import { spawnSync } from "node:child_process";
import { npxSpawn, npxSync } from "./npx.mjs";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";

const argv = process.argv.slice(2).filter((a) => a !== "--prepsat");
const prepsat = process.argv.includes("--prepsat");
const PLATNY = /^[a-z0-9](?:[a-z0-9-]{0,48}[a-z0-9])?$/;

// Názov webu (worker) z wrangler.jsonc, ktorý vyrába export (prvý riadok je komentár).
function nazevWebu() {
  try {
    return JSON.parse(readFileSync("wrangler.jsonc", "utf8").replace(/^\s*\/\/.*$/gm, "")).name || "rodokmen";
  } catch {
    return "rodokmen";
  }
}

function slug(t) {
  return String(t || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase()
    .replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 50).replace(/-+$/, "");
}

// data/web.json (aj s BOM z Windows). Nečitateľný súbor nasadenie zastaví: s predvoleným názvom by sa pri novom účte
// natrvalo založila iná subdoména (cez API ju zmeniť nejde). Chýbajúci súbor = bez nastavenia.
function nactiWeb() {
  try {
    return JSON.parse(readFileSync("../data/web.json", "utf8").replace(/^\uFEFF/, ""));
  } catch (e) {
    if (e.code === "ENOENT") return {};
    console.error(`CHYBA: data/web.json sa nedá prečítať (${e.message}) – oprav ho a spusti nasadenie znova.`);
    process.exit(1);
  }
}

function subdomenaZWebu() {
  const web = nactiWeb();
  return slug(web.cloudflare?.nazev) || slug(web.nazev) || "rodokmen";
}

// --volno [<názov> …]: je subdoména <názov>.workers.dev voľná? Pýta sa DNS Cloudflare (DoH), nie počítača –
// ten by si „neexistuje“ zapamätal a novú adresu by potom až 30 minút nevidel. Obsadená subdoména má záznam
// pre *.<názov>.workers.dev; prázdna odpoveď = pravdepodobne voľná (istotu dá až nasadenie, to potom skúsi variant s číslom).
if (argv[0] === "--volno") {
  const doh = process.env.RODOKMEN_DOH || "https://cloudflare-dns.com/dns-query";
  let obsazeno = false;
  for (const nazev of argv.length > 1 ? argv.slice(1) : [subdomenaZWebu()]) {   // bez názvu: ten z web.json
    if (!PLATNY.test(nazev)) {
      console.log(`${nazev}: nedá sa použiť – len malé písmená bez diakritiky, číslice a pomlčky (najviac 50 znakov)`);
      process.exit(2);
    }
    const r = await fetch(`${doh}?name=${nazevWebu()}.${nazev}.workers.dev&type=A`, { headers: { accept: "application/dns-json" } });
    const ma = ((await r.json()).Answer || []).length > 0;
    obsazeno ||= ma;
    console.log(`${nazev}: ${ma ? "obsadené" : "voľné (pravdepodobne)"}  →  https://${nazevWebu()}.${nazev}.workers.dev`);
  }
  process.exit(obsazeno && argv.length <= 2 ? 1 : 0);
}
if (argv.length) {
  console.error(`CHYBA: neznámy prepínač ${argv[0]} (poznám --volno <názov> a --prepsat).`);
  process.exit(2);
}

if (!existsSync("wrangler.jsonc") || !existsSync("cloudflare/worker.js")) {
  console.error("CHYBA: chýba wrangler.jsonc alebo cloudflare/worker.js – spusti `npm run nasadit-cloudflare` (vyrobí ich export).");
  process.exit(1);
}

const zaklad = subdomenaZWebu();
const navrhy = [zaklad, ...[0, 1, 2].map(() => `${zaklad}-${Math.floor(1000 + Math.random() * 9000)}`)];


function nasad(subdomena) {
  const slozka = resolve(".wrangler", "subdomena");
  mkdirSync(slozka, { recursive: true });
  writeFileSync(resolve(slozka, "package.json"), JSON.stringify({ name: subdomena, private: true }) + "\n");
  return new Promise((hotovo) => {
    let text = "";
    // relatívna cesta: bez medzier aj v záložnej ceste cez shell (projekt v „C:\Users\Ján Novák\…“)
    const p = npxSpawn(["-y", "wrangler@4", "deploy", "--config", join("..", "..", "wrangler.jsonc")],
      { cwd: slozka, stdio: ["inherit", "pipe", "pipe"] });
    p.stdout.on("data", (d) => { process.stdout.write(d); text += d; });
    p.stderr.on("data", (d) => { process.stderr.write(d); text += d; });
    p.on("close", (kod) => hotovo({ kod, text }));
  });
}

// Nie je na účte už web s rovnakým názvom z iného projektu?
const webNazev = nazevWebu();
let minule = "";
try {
  minule = readFileSync(resolve(".wrangler", "adresa.txt"), "utf8").trim();
} catch {}
if (!prepsat && !minule.startsWith(`https://${webNazev}.`)) {
  const r = npxSync(["-y", "wrangler@4", "deployments", "list", "--name", webNazev, "--json"], { encoding: "utf8" });
  if (r.status === 0) {
    console.error(`\nNa účte Cloudflare už web „${webNazev}“ je – pravdepodobne z iného projektu rodokmeňa. Nahratím by som ho prepísal.`,
      `\nDaj tomuto projektu iný názov webu: v data/web.json "cloudflare": {"web": "${webNazev}-…"} (malé písmená,`,
      "pomlčky) a spusti nasadenie znova. Ak je to naozaj ten istý projekt (napríklad z iného počítača):",
      "`node scripts/nasadit_cloudflare.mjs --prepsat`.");
    process.exit(1);
  }
  // 10007 = taký web na účte nie je; iná chyba (neprihlásený, nový účet) – nasadenie ju ohlási samo
}

let vystup;
for (const subdomena of navrhy) {
  vystup = await nasad(subdomena);
  if (vystup.kod === 0 || !/Could not automatically register/i.test(vystup.text)) break;
  console.log(`\nSubdoména „${subdomena}.workers.dev“ je obsadená, skúšam inú…\n`);
}

if (vystup.kod !== 0) {
  if (/verify your email/i.test(vystup.text)) {
    console.error("\nCloudflare chce pred prvým nasadením overený e-mail účtu. Nech používateľ otvorí dash.cloudflare.com,",
      "v pruhu hore alebo v Profile (My Profile) klikne na overenie e-mailu a potvrdí odkaz v pošte.",
      "Potom spusti nasadenie znova – subdoména už zostane.");
  } else if (/not (logged in|authenticated)|wrangler login/i.test(vystup.text)) {
    console.error("\nNie si prihlásený k Cloudflare: `npx -y wrangler@4 login` (súhlas v prehliadači do 2 minút), potom znova.");
  } else if (/workers\/onboarding/.test(vystup.text)) {
    console.error("\nSubdoménu workers.dev sa nepodarilo založiť. Zvoľ ju raz ručne na odkaze vyššie (Workers → onboarding)",
      "a spusti nasadenie znova – alebo daj do data/web.json iný cloudflare.nazev.");
  }
  process.exit(vystup.kod ?? 1);
}

const adresa = (vystup.text.match(/https:\/\/[a-z0-9.-]+\.workers\.dev/i) || [])[0];
if (!adresa) {
  console.log("NEOVERENÉ: web je nahratý, ale jeho adresu som vo výstupe nenašiel – skontroluj ju: node scripts/overit.mjs --url <adresa>");
  process.exit(3);   // ako overit.mjs: nahraté, ale neoverené
}
writeFileSync(resolve(".wrangler", "adresa.txt"), adresa + "\n");   // pre neskoršie `npm run overit`
console.log(`\nWeb je nahratý: ${adresa}`);
const r = spawnSync("node", ["scripts/overit.mjs", "--url", adresa], { stdio: "inherit" });
process.exit(r.status ?? 1);
