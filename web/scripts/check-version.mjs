// The desktop app learns about updates only from public/version.json, so it
// must name the same version as the site's release (src/lib/site.ts).
// A release that forgets to bump it never reaches existing users.
import { readFileSync } from "node:fs";

const site = readFileSync(new URL("../src/lib/site.ts", import.meta.url), "utf8");
const json = JSON.parse(readFileSync(new URL("../public/version.json", import.meta.url), "utf8"));
const release = site.match(/release\s*=\s*\{[\s\S]*?version:\s*"([^"]+)"/)?.[1];

const problems = [];
if (!release) problems.push("could not read release.version from src/lib/site.ts");
if (json.version !== release) problems.push(`public/version.json says ${json.version}, site.ts says ${release}`);
if (!/^https:\/\/(trhariharasudhan\.github\.io|github\.com\/trhariharasudhan)\//.test(json.download || ""))
  problems.push("public/version.json download must be our own site or GitHub");

if (problems.length) {
  console.error("version: " + problems.join("; "));
  process.exit(1);
}
console.log(`version: ${release} matches the app's update file`);
