// Ensures Remotion's Chrome Headless Shell is installed before rendering.
//
// Why: Remotion unpacks the browser with extract-zip 2.0.1, which silently stalls
// on Node >= 26 (the promise never settles, the event loop drains, node exits 0).
// The result is a half-extracted folder, and Remotion never retries because the
// folder already exists, so every later render fails with "No browser found".
//
// Fix: download through Remotion in a child process (a silent exit there cannot
// kill the caller), then unpack the zip with the system `unzip` if needed.
// Usage: import { ensureBrowser } from "./ensure-browser.mjs"; ensureBrowser(root)
//        or: node scripts/ensure-browser.mjs
import { spawnSync } from "node:child_process";
import { chmodSync, existsSync, readdirSync, rmSync } from "node:fs";
import os from "node:os";
import path from "node:path";

function platformDir() {
  const p = os.platform();
  const arm = os.arch() === "arm64";
  if (p === "linux") return arm ? "linux-arm64" : "linux64";
  if (p === "darwin") return arm ? "mac-arm64" : "mac-x64";
  if (p === "win32") return "win64";
  throw new Error(`Desteklenmeyen platform: ${p}`);
}

export function browserPaths(root) {
  const plat = platformDir();
  const downloads = path.join(root, "node_modules/.remotion/chrome-headless-shell");
  const outDir = path.join(downloads, plat);
  const exeName = plat === "win64" ? "chrome-headless-shell.exe" : "chrome-headless-shell";
  return {
    downloads,
    outDir,
    zip: path.join(downloads, `chrome-headless-shell-${plat}.zip`),
    exe: path.join(outDir, `chrome-headless-shell-${plat}`, exeName),
  };
}

function downloadViaRemotion(root) {
  const code =
    'import("@remotion/renderer").then(r => r.ensureBrowser({ logLevel: "error" }))' +
    '.catch(e => { console.error(e?.message ?? e); process.exit(1); })';
  spawnSync(process.execPath, ["-e", code], { cwd: root, stdio: "inherit" });
}

function unzipWithSystem(zip, outDir) {
  const res = spawnSync("unzip", ["-q", "-o", zip, "-d", outDir], { stdio: "inherit" });
  if (res.error || res.status !== 0) return false;
  rmSync(zip, { force: true });
  return true;
}

export function ensureBrowser(root) {
  const p = browserPaths(root);
  if (existsSync(p.exe)) return p.exe;

  // A leftover partial folder blocks Remotion from ever retrying.
  if (existsSync(p.outDir)) rmSync(p.outDir, { recursive: true, force: true });

  // The zip may already be on disk from an earlier stalled attempt.
  if (!existsSync(p.zip)) downloadViaRemotion(root);

  if (!existsSync(p.exe) && existsSync(p.zip)) {
    if (existsSync(p.outDir)) rmSync(p.outDir, { recursive: true, force: true });
    unzipWithSystem(p.zip, p.outDir);
  }

  if (!existsSync(p.exe)) {
    const found = existsSync(p.outDir) ? readdirSync(p.outDir).join(", ") : "klasör yok";
    throw new Error(
      `Chrome Headless Shell kurulamadı (${p.exe}; içerik: ${found}). ` +
        "Sistemde 'unzip' kurulu olmalı ya da Node 24 ile çalıştırılmalı.",
    );
  }
  if (os.platform() !== "win32") chmodSync(p.exe, 0o755);
  return p.exe;
}

if (process.argv[1] && path.resolve(process.argv[1]) === new URL(import.meta.url).pathname) {
  const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
  console.log("Tarayıcı:", ensureBrowser(root));
}
