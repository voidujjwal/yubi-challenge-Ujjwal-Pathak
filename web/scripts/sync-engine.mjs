// Copy the engine (../src/bondengine) and its calendars (../data/holidays.json) next to the
// Vercel Python function, so a deploy whose root is web/ carries them. The copy is generated,
// never edited and never committed (see .gitignore): the repository's src/ is the only source.
import { cpSync, rmSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const web = join(dirname(fileURLToPath(import.meta.url)), "..");
const out = join(web, "api", "_engine");
rmSync(out, { recursive: true, force: true });
mkdirSync(out, { recursive: true });
cpSync(join(web, "..", "src", "bondengine"), join(out, "bondengine"), {
  recursive: true,
  filter: (src) => !src.includes("__pycache__"),
});
cpSync(join(web, "..", "data", "holidays.json"), join(out, "holidays.json"));
// The sample files the upload page offers (/samples/*.csv): the repository's data/ is their source.
const samples = join(web, "public", "samples");
mkdirSync(samples, { recursive: true });
for (const f of ["sample_bonds.csv", "sample_quotes.csv", "hostile_bonds.csv", "hostile_quotes.csv"]) {
  cpSync(join(web, "..", "data", f), join(samples, f));
}
console.log("engine synced to api/_engine, sample files to public/samples");
