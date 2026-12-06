// `npm run dev`: the Python API (dev_api.py, port 5328) and `next dev`, together.
import { spawn, spawnSync } from "node:child_process";

spawnSync("node", ["scripts/sync-engine.mjs"], { stdio: "inherit" });   // the sample files for /batch

const hasUv = spawnSync("uv", ["--version"]).status === 0;
const [cmd, args] = hasUv
  ? ["uv", ["run", "--frozen", "--project", "..", "python", "dev_api.py"]]
  : [process.env.PYTHON || "python3", ["dev_api.py"]];
const api = spawn(cmd, args, { stdio: "inherit" });
const next = spawn("npx", ["next", "dev", ...process.argv.slice(2)], { stdio: "inherit" });
const stop = () => { api.kill(); next.kill(); };
process.on("SIGINT", stop);
process.on("SIGTERM", stop);
api.on("exit", (code) => { if (code) { console.error(`API exited (${code})`); next.kill(); process.exit(code); } });
next.on("exit", (code) => { api.kill(); process.exit(code ?? 0); });
