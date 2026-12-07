// Kanal kodu depo dışında durur: react/remotion motorun node_modules'undan,
// ortak paketler `@studio/packages` alias'ından çözülür. remotion.config.ts ve render betikleri paylaşır.
import path from "node:path";

export const webpackOverride = (engineRoot) => (config) => ({
  ...config,
  resolve: {
    ...config.resolve,
    modules: [path.join(engineRoot, "node_modules"), "node_modules"],
    alias: {
      ...config.resolve?.alias,
      "@studio/packages": path.join(engineRoot, "src/packages"),
    },
  },
});
