# Ortak Render Motoru (`core/engine-remotion`)

Bu klasör, tüm marka gruplarının paylaştığı **tek** Remotion + Three.js render motorudur.

## Paket Yapısı (`src/packages/`)
- `kit/` — 3D boyama/mürekkep/gölge/grade efektleri (`grade.ts`, `ink.ts`, `lensblur.ts`, `paint.ts`, `shade.ts`)
- `rig-2d/` — Bölümden bağımsız 2D çöp adam IK rig, merkezi `facing` bükülme kuralı, deterministik easing/walk/look/hitstop yardımcıları (`figure.tsx`, `anim.ts`, `math.ts`, `types.ts`)
- `shots/` — Tam ekran durağan plan oynatıcı (`ShotPlayer`: kamera hareketi, SFX vuruşları, whip geçiş), 2–4 kelimelik konuşmacı etiketli altyazı (`BlockCaptions`) ve konturlu SVG yazı
- `captions/` — `docs/PLATFORMS.md` ortak `9:16` güvenli alan kılavuzu (`SafeZoneGuide.tsx`) ve kelime vurgulu altyazı (`WordCaptions.tsx`)
- `toon/` — Kodla çizilen karikatür oyunculuğu: kelime zamanından ağız, düzensiz göz kırpma, nefes/salınım, easing ve titrek el çizimi filtresi (`WobbleFilter`)

## Kanal Kompozisyonları
Motor kanal adı içermez. `groups/<slug>/remotion/index.tsx` dosyası `export const Compositions: React.FC` verir; `scripts/link-channels.mjs` bunları git dışı `src/compositions/registry.gen.tsx` kaydında birleştirir (`npm run channels`; `studio`/`render`/`typecheck`, `remotion` CLI ve render betikleri bunu kendisi çalıştırır). Yeni kanal ekledikten sonra açık olan Studio yeniden başlatılır.

Kanal kodu ortak paketleri `@studio/packages/<paket>`, bölüm dosyalarını `../episodes/<bölüm>/scene/...` ile alır. `react`/`remotion` motorun `node_modules` klasöründen çözülür (`scripts/webpack-override.mjs`, `tsconfig.json` `paths`).

## Render Betikleri (`scripts/`)
- `link-channels.mjs` — Kanal kompozisyon kaydını üretir
- `gpu.mjs` — NVIDIA PRIME offload algılama (`RENDER_NVIDIA=1/0`, Intel fallback)
- `render-chunk.mjs` — Kanaldan bağımsız parçalı MP4 render (`--comp`, `--from`, `--to`, `--out`, `--concurrency 1`, `--crf 17`)

## Kurulum & Tip Kontrolü
- Bağımlılıkları kurmak için: `cd core/engine-remotion && npm install`
- Tip kontrolü: `cd core/engine-remotion && npm run typecheck`
- `groups/<slug>/` içine asla ayrı `package.json` veya `node_modules` konulmaz.
