// `npm run data`: spustí ../tools/export_web.py prvým funkčným Pythonom 3.
// macOS/Linux: python3; Windows: python alebo py -3 („python3“ tam býva len nefunkčný alias z Microsoft Store).
// -X utf8: s -I sa premenná PYTHONUTF8 ignoruje, na Windows by inak výstup a súbory boli v cp1250.
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

// Astro 7 potrebuje Node ≥ 22.12 – povedať to hneď a zrozumiteľne, nie až chybou pri `astro build`.
const [maj, min] = process.versions.node.split(".").map(Number);
if (maj < 22 || (maj === 22 && min < 12)) {
  console.error(`CHYBA: web potrebuje Node 22.12 alebo novší, tu je ${process.versions.node}. Nainštaluj aktuálny ` +
    "Node LTS (macOS: brew install node, Windows: winget install OpenJS.NodeJS.LTS, potom reštart Claude Code) a spusti znova.");
  process.exit(1);
}

const script = fileURLToPath(new URL("../../tools/export_web.py", import.meta.url));
const candidates = process.platform === "win32"
  ? [["python"], ["py", "-3"], ["python3"]]
  : [["python3"], ["python"]];

for (const [cmd, ...pre] of candidates) {
  const probe = spawnSync(cmd, [...pre, "-c", "import sys; sys.exit(sys.version_info < (3, 9))"], { stdio: "ignore" });
  if (probe.status !== 0) continue;
  const run = spawnSync(cmd, [...pre, "-I", "-X", "utf8", script, ...process.argv.slice(2)], { stdio: "inherit" });
  if (run.status === 0) {   // druhý krok: historické udalosti na stránkach osôb (data/historicke_udalosti.md → src/generated/udalosti.json)
    const nastroj = fileURLToPath(new URL("../../tools/udalosti.py", import.meta.url));
    if (!existsSync(nastroj)) {   // projekt bez nástroja: prázdny súbor, sekcia sa nezobrazí
      const gen = fileURLToPath(new URL("../src/generated/", import.meta.url));
      mkdirSync(gen, { recursive: true });
      writeFileSync(gen + "udalosti.json", JSON.stringify({ verzia: 2, udalosti: {}, osoby: {} }));
      process.exit(0);
    }
    const ud = spawnSync(cmd, [...pre, "-I", "-X", "utf8", nastroj, "web"], { stdio: "inherit" });
    process.exit(ud.status ?? 1);
  }
  process.exit(run.status ?? 1);
}
console.error("Nenašiel som Python 3.9+ (python3, python ani py -3). Nainštalujte ho (python.org) a skúste to znova.");
process.exit(1);
