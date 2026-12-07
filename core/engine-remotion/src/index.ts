import { registerRoot } from "remotion";
import { RemotionRoot } from "./Root";

export * as kit from "./packages/kit";
export * as rig2d from "./packages/rig-2d";
export * as captions from "./packages/captions";

registerRoot(RemotionRoot);
