import { Config } from "@remotion/cli/config";
import { linkChannels } from "./scripts/link-channels.mjs";
import { webpackOverride } from "./scripts/webpack-override.mjs";

// Remotion CLI bu dosyayı motor kökünden çalıştırır.
linkChannels(process.cwd());

Config.setCachingEnabled(false);
Config.setChromiumOpenGlRenderer("angle-egl");
Config.overrideWebpackConfig(webpackOverride(process.cwd()));
