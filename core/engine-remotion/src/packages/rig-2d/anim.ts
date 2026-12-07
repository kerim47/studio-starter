// Episode-agnostic deterministic easing, hitstop, look, blink and walk helpers.
import { clamp, hash1, hash2, invLerp, lerp, smoothstep } from "./math";
import { Gait, HitstopDef, Walk } from "./types";

export { clamp, hash1, hash2, invLerp, lerp, smoothstep };

export type Ease = "io" | "o" | "i" | "back" | "soft" | "expo";

export const E: Record<Ease, (t: number) => number> = {
  io: (t) => 0.5 - 0.5 * Math.cos(Math.PI * t),
  soft: (t) => t * t * t * (t * (t * 6 - 15) + 10),
  o: (t) => 1 - Math.pow(1 - t, 3),
  i: (t) => t * t * t,
  back: (t) => {
    const c = t - 1;
    const s = 1.45;
    return 1 + (s + 1) * c * c * c + s * c * c;
  },
  expo: (t) => (t >= 1 ? 1 : 1 - Math.pow(2, -10 * t)),
};

export const ease = (a: number, b: number, f: number, e: Ease = "io"): number =>
  b <= a ? (f >= b ? 1 : 0) : E[e](clamp((f - a) / (b - a), 0, 1));

export type Key = [number, number, Ease?];

export const tr = (f: number, keys: Key[]): number => {
  if (f <= keys[0][0]) return keys[0][1];
  for (let i = 1; i < keys.length; i += 1) {
    const [t, v, e] = keys[i];
    if (f <= t) {
      const t0 = keys[i - 1][0];
      const u = t <= t0 ? 1 : (f - t0) / (t - t0);
      return lerp(keys[i - 1][1], v, E[e ?? "io"](clamp(u, 0, 1)));
    }
  }
  return keys[keys.length - 1][1];
};

export const bump = (f: number, a: number, b: number): number =>
  f <= a || f >= b ? 0 : Math.pow(Math.sin((Math.PI * (f - a)) / (b - a)), 2);

export const dampedImpulse = (age: number, amp: number, freq = 0.58, decay = 0.16): number =>
  age < 0 ? 0 : amp * Math.exp(-decay * age) * Math.sin(freq * age);

export const dampedBell = (age: number, amp: number, decay = 0.22): number =>
  age < 0 ? 0 : amp * Math.exp(-decay * age);

export const evalHitstop = (
  f: number,
  hitstops: readonly HitstopDef[]
): { ef: number; frozen: boolean; active: HitstopDef | null } => {
  for (const h of hitstops) {
    if (f >= h.at && f < h.at + h.dur) {
      return { ef: h.at, frozen: true, active: h };
    }
    const rec = 8;
    if (f >= h.at + h.dur && f < h.at + h.dur + rec) {
      const u = (f - (h.at + h.dur)) / rec;
      const snapped = 1 - Math.pow(1 - u, 1.8);
      return { ef: lerp(h.at, h.at + h.dur + rec, snapped), frozen: false, active: null };
    }
  }
  return { ef: f, frozen: false, active: null };
};

export type Look = [number, number, number, number?, number?];

export const look = (f: number, ev: Look[]) => {
  let ex = ev[0][1];
  let ey = ev[0][2];
  let hx = ex * (ev[0][3] ?? 0.85);
  let hy = ey * (ev[0][3] ?? 0.7);
  let bx = ex * (ev[0][4] ?? 0.65);
  for (const [t, x, y, h = 0.85, b = 0.65] of ev.slice(1)) {
    const te = ease(t, t + 4, f, "o");
    ex = lerp(ex, x, te);
    ey = lerp(ey, y, te);
    const th = ease(t + 8, t + 22, f, "back");
    hx = lerp(hx, x * h, th);
    hy = lerp(hy, y * h, th);
    const tb = ease(t + 16, t + 36, f, "soft");
    bx = lerp(bx, x * b, tb);
  }
  return {
    eyeX: clamp(ex * 0.85, -1, 1),
    eyeY: clamp(ey - hy * 0.45, -1, 1),
    headX: clamp(hx, -1, 1),
    headY: hy,
    bodyX: clamp(bx, -1, 1),
  };
};

export const blink = (f: number, seed: number): number => {
  let t = Math.floor(hash2(seed, 0) * 80);
  for (let i = 1; t <= f + 6; i += 1) {
    const d = f - t;
    if (d >= 0 && d < 6) return [0.5, 0.06, 0.05, 0.32, 0.68, 0.92][d];
    t += 56 + Math.floor(hash2(seed, i) * 116) + (hash2(seed + 3, i) > 0.85 ? -48 : 0);
  }
  return 1;
};

export const walk = (f: number, g: Gait, stance: number): Walk => {
  const dist = g.x1 - g.x0;
  const dir: 1 | -1 = dist >= 0 ? 1 : -1;
  const n = Math.max(1, Math.ceil(Math.abs(dist) / g.step - 0.05));
  const total = n + 1;
  const s = clamp((f - g.t0) / g.dur, 0, total);
  const pos = (k: number) => g.x0 + dir * Math.min(Math.abs(dist), g.step * k);
  const foot = (which: 0 | 1) => {
    let x = g.x0 + (which === 0 ? -stance : stance);
    let lift = 0;
    for (let k = 0; k < total; k += 1) {
      if (k % 2 !== which) continue;
      const to = pos(k + 1) + (which === 0 ? -stance : stance);
      const u = clamp(s - k, 0, 1);
      if (u <= 0) break;
      const m = E.io(u);
      if (u < 1) lift = Math.sin(Math.PI * u) * g.lift * (k === total - 1 ? 0.5 : 1);
      x = lerp(x, to, m);
    }
    return [x, lift] as const;
  };
  const [fa, la] = foot(0);
  const [fb, lb] = foot(1);
  const k = Math.min(total - 1, Math.floor(s));
  const u = s - k;
  const mid = (j: number) => (j <= 0 ? g.x0 : (pos(j) + pos(j - 1)) / 2);
  const x = lerp(
    mid(k),
    k === total - 1 ? g.x1 : mid(k + 1),
    lerp(u, E.io(u), k === 0 || k === total - 1 ? 1 : 0.15)
  );
  const amt = ease(0, 0.75, s, "io") * (1 - ease(total - 0.75, total, s, "io"));
  return {
    x,
    fa,
    fb,
    la,
    lb,
    bob: Math.sin(Math.PI * u) * g.bob * amt,
    amt,
    swing: Math.cos(Math.PI * s) * amt,
    dir,
    end: g.t0 + total * g.dur,
  };
};
