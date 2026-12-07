// Channel-agnostic Remotion still-frame renderer for contact sheets.
// Usage: node scripts/render-stills.mjs --comp OrnekKomp --frames 0,60,165 --out-dir /path/to/stills [--props '{}']
import { bundle } from "@remotion/bundler";
import { renderStill, selectComposition } from "@remotion/renderer";
import { mkdirSync, rmSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { ensureBrowser } from "./ensure-browser.mjs";
import { gpu } from "./gpu.mjs";
import { linkChannels } from "./link-channels.mjs";
import { webpackOverride } from "./webpack-override.mjs";

function parseArgs(argv) {
  const out = { props: {}, frames: [] };
  for (let i = 0; i < argv.length; i += 1) {
    const a = argv[i];
    if (a === "--comp") out.comp = argv[++i];
    else if (a === "--frames") out.frames = argv[++i].split(",").map((v) => Number(v.trim()));
    else if (a === "--out-dir") out.outDir = argv[++i];
    else if (a === "--props") out.props = JSON.parse(argv[++i]);
  }
  return out;
}

const args = parseArgs(process.argv.slice(2));
if (!args.comp || !args.frames.length || !args.outDir) {
  console.error("Usage: node scripts/render-stills.mjs --comp <id> --frames <f1,f2,...> --out-dir <dir> [--props '{}']");
  process.exit(1);
}

console.error("GPU:", gpu(true));
const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const tmpBundle = path.join(os.tmpdir(), `ms-stills-${process.pid}`);
const chromiumOptions = { gl: "angle-egl" };

mkdirSync(args.outDir, { recursive: true });
linkChannels(root);
const browserExecutable = ensureBrowser(root);

try {
  const serveUrl = await bundle({
    entryPoint: path.join(root, "src/index.ts"),
    publicDir: path.join(root, "public"),
    outDir: tmpBundle,
    enableCaching: false,
    webpackOverride: webpackOverride(root),
  });
  const composition = await selectComposition({
    serveUrl,
    id: args.comp,
    inputProps: args.props,
    chromiumOptions,
    browserExecutable,
    timeoutInMilliseconds: 180000,
  });
  for (const frame of args.frames) {
    const outPath = path.join(args.outDir, `f${String(frame).padStart(4, "0")}.png`);
    await renderStill({
      composition,
      serveUrl,
      frame,
      inputProps: args.props,
      chromiumOptions,
      browserExecutable,
      output: outPath,
      timeoutInMilliseconds: 180000,
    });
    console.log(`Rendered frame ${frame} -> ${outPath}`);
  }
} finally {
  rmSync(tmpBundle, { recursive: true, force: true });
}
