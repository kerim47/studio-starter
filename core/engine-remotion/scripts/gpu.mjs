// NVIDIA PRIME offload for headless Chrome. Falls back cleanly to Intel if unavailable.
import { execFileSync } from "node:child_process";

export function gpu(defaultOn = true) {
  const want = process.env.RENDER_NVIDIA === undefined ? defaultOn : process.env.RENDER_NVIDIA === "1";
  if (!want) return "intel";
  try {
    execFileSync("nvidia-smi", ["-L"], { stdio: "ignore" });
  } catch {
    return "intel";
  }
  process.env.__NV_PRIME_RENDER_OFFLOAD = "1";
  process.env.__GLX_VENDOR_LIBRARY_NAME = "nvidia";
  process.env.__EGL_VENDOR_LIBRARY_FILENAMES = "/usr/share/glvnd/egl_vendor.d/10_nvidia.json";
  return "nvidia";
}
