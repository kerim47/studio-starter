// groups/<slug>/remotion/index.tsx dosyalarını tarar ve git dışı kayıt dosyasını üretir.
// Her kanal `export const Compositions: React.FC` verir. Kanal yoksa kayıt boştur.
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

export function linkChannels(engineRoot) {
  const groupsDir = path.resolve(engineRoot, "../../groups");
  const outFile = path.join(engineRoot, "src/compositions/registry.gen.tsx");
  const slugs = existsSync(groupsDir)
    ? readdirSync(groupsDir)
        .filter((slug) => existsSync(path.join(groupsDir, slug, "remotion/index.tsx")))
        .sort()
    : [];

  const source = [
    "// ÜRETİLMİŞ DOSYA (scripts/link-channels.mjs) — elle düzenleme, git'e ekleme.",
    'import React from "react";',
    ...slugs.map((slug, i) => `import { Compositions as C${i} } from "../../../../groups/${slug}/remotion/index";`),
    "",
    "export const ChannelCompositions: React.FC = () => (",
    "  <>",
    ...slugs.map((_, i) => `    <C${i} />`),
    "  </>",
    ");",
    "",
  ].join("\n");

  mkdirSync(path.dirname(outFile), { recursive: true });
  if (!existsSync(outFile) || readFileSync(outFile, "utf8") !== source) writeFileSync(outFile, source);
  return slugs;
}

// import.meta kullanılmaz: remotion.config.ts bu dosyayı CommonJS'e paketler.
if (process.argv[1]?.endsWith("link-channels.mjs")) {
  const slugs = linkChannels(path.resolve(path.dirname(process.argv[1]), ".."));
  console.log(`Kanal kaydı: ${slugs.length ? slugs.join(", ") : "kanal yok"}`);
}
