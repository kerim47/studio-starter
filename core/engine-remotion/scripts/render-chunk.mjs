// Channel-agnostic chunked Remotion renderer (silent MP4).
// Usage: node scripts/render-chunk.mjs --comp SafeZoneTest --from 0 --to 90 --out out.mp4 [--concurrency 1] [--crf 17] [--scale 1] [--props '{}']
import { bundle } from "@remotion/bundler";
import { renderMedia, selectComposition } from "@remotion/renderer";
import { rmSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { ensureBrowser } from "./ensure-browser.mjs";
import { gpu } from "./gpu.mjs";
import { linkChannels } from "./link-channels.mjs";
import { webpackOverride } from "./webpack-override.mjs";

function parseArgs(argv) {
  const out = { concurrency: 1, crf: 17, scale: 1, props: {} };
  for (let i = 0; i < argv.length; i += 1) {
    const a = argv[i];
    if (a === "--comp") out.comp = argv[++i];
    else if (a === "--from") out.from = Number(argv[++i]);
    else if (a === "--to") out.to = Number(argv[++i]);
    else if (a === "--out") out.out = argv[++i];
    else if (a === "--concurrency") out.concurrency = Number(argv[++i]);
    else if (a === "--crf") out.crf = Number(argv[++i]);
    else if (a === "--scale") out.scale = Number(argv[++i]);
    else if (a === "--props") out.props = JSON.parse(argv[++i]);
  }
  return out;
}

const args = parseArgs(process.argv.slice(2));
if (!args.comp || args.from === undefined || args.to === undefined || !args.out) {
  console.error("Usage: node scripts/render-chunk.mjs --comp <id> --from <f> --to <t> --out <mp4> [--concurrency 1] [--crf 17] [--props '{}']");
  process.exit(1);
}

console.error("GPU:", gpu(true));
const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const tmpBundle = path.join(os.tmpdir(), `ms-render-${process.pid}`);
const chromiumOptions = { gl: "angle-egl" };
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
  const t0 = Date.now();
  await renderMedia({
    composition,
    serveUrl,
    inputProps: args.props,
    chromiumOptions,
    browserExecutable,
    outputLocation: args.out,
    timeoutInMilliseconds: 180000,
    codec: "h264",
    crf: args.crf,
    scale: args.scale,
    muted: true,
    imageFormat: "jpeg",
    jpegQuality: 95,
    frameRange: [args.from, args.to - 1],
    concurrency: args.concurrency,
  });
  const n = args.to - args.from;
  const elapsed = (Date.now() - t0) / 1000;
  console.log(`${n} frames rendered in ${elapsed.toFixed(1)}s (${(elapsed / Math.max(1, n)).toFixed(3)}s/frame)`);
} finally {
  rmSync(tmpBundle, { recursive: true, force: true });
}
