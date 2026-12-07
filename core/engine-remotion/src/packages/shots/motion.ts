// Pure, frame-derived camera motion for full-frame still shots (deterministic, seek-safe).

export interface CameraKey {
  scale: number;
  x?: number;
  y?: number;
}

export interface Shot {
  start: number; // seconds
  end: number; // seconds
  src: string;
  from: CameraKey;
  to: CameraKey;
  whip?: 1 | -1; // slide direction of the incoming whip
}

export interface SfxCue {
  id: string;
  at: number; // seconds
  gain: number; // dB; louder cues hit harder
}

export interface Hit {
  frame: number;
  strength: number; // 0..1
}

const MERGE_FRAMES = 6;
const FLASH_OPACITY = [0.3, 0.15]; // two frames, never washes the picture out
const SHAKE_FRAMES = 6;
const PUNCH_FRAMES = 9;
const WHIP_PX = [70, 32, 10];
const WHIP_BLUR = [0, 3, 1]; // the first frame of a shot is always sharp
// Uneven, non-mirrored offsets so impacts read as a hand-held jolt rather than a sine wobble.
const JOLT: ReadonlyArray<readonly [number, number]> = [
  [0.8, -1], [-1, 0.6], [0.7, 0.8], [-0.55, -0.5], [0.4, 0.25], [-0.2, -0.15],
];

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));

export const buildHits = (cues: readonly SfxCue[], fps: number): Hit[] => {
  const merged: { frame: number; gain: number }[] = [];
  for (const c of [...cues].sort((a, b) => a.at - b.at)) {
    const frame = Math.round(c.at * fps);
    const last = merged[merged.length - 1];
    if (last && frame - last.frame < MERGE_FRAMES) last.gain = Math.max(last.gain, c.gain);
    else merged.push({ frame, gain: c.gain });
  }
  return merged.map(({ frame, gain }) => ({ frame, strength: clamp((gain + 20) / 14, 0.3, 1) }));
};

export interface CameraState {
  scale: number;
  x: number;
  y: number;
  blur: number;
  flash: number;
}

export const cameraAt = (
  frame: number,
  fps: number,
  shot: Shot,
  shotIndex: number,
  hits: readonly Hit[],
  flashAt: readonly number[], // seconds; only the big impacts
  width: number,
  height: number,
): CameraState => {
  const first = Math.round(shot.start * fps);
  const length = Math.max(1, Math.round(shot.end * fps) - first);
  const p = clamp((frame - first) / length, 0, 1);
  const lerp = (a: number, b: number) => a + (b - a) * p;

  let scale = lerp(shot.from.scale, shot.to.scale);
  // slow irregular hand-held drift on top of the linear move
  let x = lerp(shot.from.x ?? 0, shot.to.x ?? 0) + Math.sin(frame * 0.083) * 4 + Math.sin(frame * 0.197 + 1.3) * 2;
  let y = lerp(shot.from.y ?? 0, shot.to.y ?? 0) + Math.sin(frame * 0.061 + 2.1) * 5 + Math.sin(frame * 0.151) * 2;

  for (const h of hits) {
    const d = frame - h.frame;
    if (d < 0 || d >= PUNCH_FRAMES) continue;
    scale += 0.075 * h.strength * (1 - d / PUNCH_FRAMES) ** 2;
    if (d < SHAKE_FRAMES) {
      const amp = 28 * h.strength * (1 - d / SHAKE_FRAMES);
      x += JOLT[d][0] * amp;
      y += JOLT[d][1] * amp;
    }
  }

  // never reveal the canvas behind the image
  const mx = ((scale - 1) * width) / 2;
  const my = ((scale - 1) * height) / 2;
  x = clamp(x, -mx, mx);
  y = clamp(y, -my, my);

  // a flash that lands on a cut waits one frame so the new shot is seen clean first
  let flash = 0;
  for (const at of flashAt) {
    let start = Math.round(at * fps);
    if (start === first && shotIndex > 0) start += 1;
    flash = Math.max(flash, FLASH_OPACITY[frame - start] ?? 0);
  }

  let blur = 0;
  const local = frame - first;
  if (shotIndex > 0 && local >= 0 && local < WHIP_PX.length) {
    const dx = WHIP_PX[local] * (shot.whip ?? 1);
    x += dx;
    scale *= 1 + (2 * Math.abs(dx)) / width + 0.02;
    blur = WHIP_BLUR[local];
  }

  return { scale, x, y, blur, flash };
};
