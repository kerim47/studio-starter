// Channel-agnostic helpers for code-drawn cartoon acting. Everything is a pure function of time.
import React from "react";

export const clamp = (v: number, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));
export const lerp = (a: number, b: number, p: number) => a + (b - a) * p;
export const frac = (v: number) => v - Math.floor(v);
export const hash = (n: number) => frac(Math.sin(n * 127.1 + 311.7) * 43758.5453);

// 0..1 progress of t inside [a, b], with common easings
export const prog = (t: number, a: number, b: number) => clamp((t - a) / (b - a));
export const smooth = (t: number, a: number, b: number) => {
  const p = prog(t, a, b);
  return p * p * (3 - 2 * p);
};
export const backOut = (t: number, a: number, b: number) => {
  const c = prog(t, a, b) - 1;
  return 1 + 2.6 * c * c * c + 1.6 * c * c;
};
// damped bounce that starts at 1 when t == at, 0 before
export const ring = (t: number, at: number, decay = 5, freq = 22) =>
  t < at ? 0 : Math.exp(-(t - at) * decay) * Math.cos((t - at) * freq);

export interface TalkWord {
  start: number;
  end: number;
  who: string;
}

// Mouth openness 0..1: closed between words, flapping at syllable rate inside them.
export const mouthOpen = (words: readonly TalkWord[], who: string, t: number): number => {
  const i = words.findIndex((w) => w.who === who && t >= w.start && t <= w.end);
  if (i < 0) return 0;
  const w = words[i];
  const len = w.end - w.start;
  const syllables = Math.max(1, Math.round(len / 0.22));
  const p = (t - w.start) / len;
  const flap = Math.abs(Math.sin(p * Math.PI * syllables));
  const size = 0.75 + 0.25 * hash(i);
  return clamp((0.22 + 0.78 * flap) * size);
};

// Irregular blinks (never metronomic). Returns eyelid closure 0..1; closes faster than it opens.
export const blink = (t: number, seed: number): number => {
  const slot = 2.7;
  const k = Math.floor(t / slot);
  let v = 0;
  for (const j of [k - 1, k]) {
    const at = j * slot + 0.35 + hash(j * 7 + seed) * 2.0;
    const times = hash(j * 13 + seed) > 0.8 ? [at, at + 0.24] : [at];
    for (const b of times) {
      const d = t - b;
      if (d >= 0 && d < 0.06) v = Math.max(v, d / 0.06);
      else if (d >= 0.06 && d < 0.18) v = Math.max(v, 1 - (d - 0.06) / 0.12);
    }
  }
  return v;
};

export const breath = (t: number, seed = 0) => Math.sin(t * 1.65 + seed * 2.3);
export const sway = (t: number, seed = 0) => 0.6 * Math.sin(t * 0.9 + seed) + 0.4 * Math.sin(t * 2.3 + seed * 3.1);

// Hand-drawn "boiling line" filter: apply with filter={`url(#${id})`}. Redraws every `hold` frames.
export const WobbleFilter: React.FC<{ id: string; frame: number; amount?: number; hold?: number }> = ({
  id,
  frame,
  amount = 5,
  hold = 4,
}) => (
  <filter id={id} x="-5%" y="-5%" width="110%" height="110%" colorInterpolationFilters="sRGB">
    <feTurbulence type="fractalNoise" baseFrequency="0.018" numOctaves={1} seed={1 + (Math.abs(Math.floor(frame / hold)) % 5)} result="n" />
    <feDisplacementMap in="SourceGraphic" in2="n" scale={amount} xChannelSelector="R" yChannelSelector="G" />
  </filter>
);
