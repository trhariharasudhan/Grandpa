// Every internal link and asset in the exported site must point at a file
// that exists. Run after `npm run build`.
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const OUT = fileURLToPath(new URL("../out/", import.meta.url));
const BASE = "/Grandpa";

function htmlFiles(dir) {
  return readdirSync(dir).flatMap((n) => {
    const p = join(dir, n);
    if (statSync(p).isDirectory()) return n === "_next" ? [] : htmlFiles(p);
    return n.endsWith(".html") ? [p] : [];
  });
}

let bad = 0;
let checked = 0;
for (const file of htmlFiles(OUT)) {
  const html = readFileSync(file, "utf8");
  for (const m of html.matchAll(/\s(?:href|src)="([^"]+)"/g)) {
    let url = m[1].replace(/&amp;/g, "&");
    if (!url.startsWith(BASE + "/") && url !== BASE) continue; // external or anchor
    url = url.slice(BASE.length).split("#")[0].split("?")[0] || "/";
    checked++;
    const target = join(OUT, url);
    const ok = url.endsWith("/") ? existsSync(join(target, "index.html")) : existsSync(target);
    if (!ok) {
      bad++;
      console.log(`missing: ${url}  (in ${file.slice(OUT.length)})`);
    }
  }
}
console.log(`links: ${checked} checked, ${bad} missing`);
process.exit(bad ? 1 : 0);
