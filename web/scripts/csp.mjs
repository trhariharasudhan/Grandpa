// After `next build`: give every exported HTML page a Content Security Policy
// that allows only this site's own scripts plus the exact inline scripts on
// that page (by SHA-256). GitHub Pages cannot send headers, so it is a <meta>.
// A page with an inline script that is not hashed would break, so this runs
// in CI and fails the build if anything is off.
import { createHash } from "node:crypto";
import { readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const OUT = fileURLToPath(new URL("../out/", import.meta.url));

function htmlFiles(dir) {
  return readdirSync(dir).flatMap((name) => {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) return name === "_next" ? [] : htmlFiles(p);
    return name.endsWith(".html") ? [p] : [];
  });
}

const inline = /<script(?![^>]*\bsrc=)([^>]*)>([\s\S]*?)<\/script>/g;
let pages = 0;
for (const file of htmlFiles(OUT)) {
  let html = readFileSync(file, "utf8");
  if (html.includes('http-equiv="Content-Security-Policy"')) continue;
  const hashes = new Set();
  for (const m of html.matchAll(inline)) {
    const attrs = m[1];
    if (/type="application\/(ld\+)?json"/.test(attrs)) continue; // data, never run
    hashes.add(`'sha256-${createHash("sha256").update(m[2], "utf8").digest("base64")}'`);
  }
  // Only the web app runs a model: it may compile WebAssembly, fetch the
  // model files from Hugging Face and the engine library from GitHub, and
  // talk to the account service (Supabase).
  const tryPage = /[\\/]chat[\\/]index\.html$/.test(file);
  const wasm = tryPage ? " 'wasm-unsafe-eval'" : "";
  const modelHosts = tryPage
    ? " https://huggingface.co https://*.huggingface.co https://*.hf.co https://raw.githubusercontent.com https://hprrwjmkusbxpyqjxxti.supabase.co https://api.github.com"
    : " https://hprrwjmkusbxpyqjxxti.supabase.co"; // every page: the visit count
  const policy = [
    "default-src 'self'",
    `script-src 'self'${wasm} ${[...hashes].join(" ")}`.trim(),
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data:",
    "font-src 'self'",
    `connect-src 'self'${modelHosts}`,
    "worker-src 'self' blob:",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
  ].join("; ");
  const meta = `<meta http-equiv="Content-Security-Policy" content="${policy}"/>`;
  if (!/<head>/.test(html)) throw new Error(`no <head> in ${file}`);
  html = html.replace("<head>", `<head>${meta}`);
  writeFileSync(file, html);
  pages++;
}
if (pages === 0) throw new Error("csp: no pages found in out/");
console.log(`csp: policy added to ${pages} pages`);
