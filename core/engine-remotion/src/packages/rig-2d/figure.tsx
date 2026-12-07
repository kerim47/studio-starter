// Proportional 2D stick-figure IK rig with 3D spherical face projection and central facing bend rule.
import React from "react";
import { blink, clamp, hash2, lerp } from "./anim";
import { Build, CharDef, Pose, V } from "./types";

export const OUTLINE = "#171923";

export const build = (c: CharDef, seed: number, o: Partial<Build> = {}): Build => {
  const H = c.height;
  const thin =
    c.arch === "minimal" || c.arch === "tall"
      ? 0.85
      : c.arch === "heavy" || c.arch === "broad" || c.arch === "pear"
        ? 1.25
        : 1;
  return {
    c,
    seed,
    headR: 38 * c.head * (c.arch === "big_head" ? 1.18 : c.arch === "small_head" ? 0.85 : 1),
    thigh: 68 * c.leg * H,
    shin: 68 * c.leg * H,
    torso: 96 * H,
    neck: (c.arch === "long_neck" ? 20 : 7) * H,
    uArm: 55 * c.arm * H,
    fArm: 53 * c.arm * H,
    sh: 25 * c.shoulder * H,
    hipW: 11 * c.shoulder * H,
    stance: 22 * c.stance * H,
    w: 20 * thin * (0.55 + 0.45 * H),
    ...o,
  };
};

export const standHip = (b: Build) => (b.thigh + b.shin) * 0.985;

export const basePose = (b: Build, x: number, ground: number, facing: -1 | 0 | 1 = 1): Pose => {
  const a = b.uArm + b.fArm;
  const dir = facing === 0 ? 1 : facing;
  return {
    x,
    y: ground - standHip(b),
    ground,
    lean: 0,
    hunch: 0,
    turn: facing * 0.65,
    headTurn: facing * 0.72,
    headPitch: 0,
    headRoll: 0,
    shrug: 0,
    fwd: 0,
    spin: 0,
    squashX: 1,
    squashY: 1,
    footL: { x: x - b.stance, y: ground },
    footR: { x: x + b.stance * 1.12, y: ground },
    kneeL: facing === 0 ? -0.35 : dir * 0.75,
    kneeR: facing === 0 ? 0.4 : dir * 0.85,
    handL: { x: -15, y: a * 0.95 },
    handR: { x: 19, y: a * 0.92 },
    elbowL: -dir * 0.55,
    elbowR: -dir * 0.65,
    eyeX: facing * 0.45,
    eyeY: 0,
    lid: 1,
    browL: 0,
    browR: 0,
    sadL: 0,
    sadR: 0,
    smile: 0,
    mouth: 0,
    breathAmp: 1,
  };
};

export const orientPose = (p: Pose, dir: number, headOverride?: number, eyeOverride?: number) => {
  const d = clamp(dir, -1, 1);
  p.turn = d;
  p.headTurn = clamp(headOverride ?? d * 1.05, -1, 1);
  p.eyeX = clamp(
    eyeOverride ?? Math.sign(p.headTurn || d) * Math.max(0.45, Math.abs(p.headTurn) * 0.75),
    -1,
    1
  );
};

const ik = (r: V, t: V, l1: number, l2: number, k: number): [V, V] => {
  const dx = t.x - r.x;
  const dy = t.y - r.y;
  const raw = Math.hypot(dx, dy) || 1e-3;
  const d = clamp(raw, Math.abs(l1 - l2) + 4, (l1 + l2) * 0.999);
  const ux = dx / raw;
  const uy = dy / raw;
  const cos = clamp((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1);
  const sin = Math.sqrt(Math.max(0, 1 - cos * cos));
  const px = uy * k;
  const py = -ux * k;
  return [
    { x: r.x + (ux * cos + px * sin) * l1, y: r.y + (uy * cos + py * sin) * l1 },
    { x: r.x + ux * d, y: r.y + uy * d },
  ];
};

const xformPt = (pt: V, pivot: V, spin: number, sqX: number, sqY: number): V => {
  if (spin === 0 && sqX === 1 && sqY === 1) return pt;
  const dx = (pt.x - pivot.x) * sqX;
  const dy = (pt.y - pivot.y) * sqY;
  const c = Math.cos(spin);
  const s = Math.sin(spin);
  return { x: pivot.x + dx * c - dy * s, y: pivot.y + dx * s + dy * c };
};

export const solve = (b: Build, p: Pose, f: number) => {
  // Central facing rule: elbows bend back, knees bend forward when turned sideways.
  const td = Math.abs(p.turn) > 0.3 ? Math.sign(p.turn) : 0;
  if (td) {
    p = {
      ...p,
      elbowL: p.handL.y > 0 && (p.absL?.w ?? 0) < 0.5 ? -td * Math.abs(p.elbowL) : p.elbowL,
      elbowR: p.handR.y > 0 && (p.absR?.w ?? 0) < 0.5 ? -td * Math.abs(p.elbowR) : p.elbowR,
      kneeL: td * Math.abs(p.kneeL),
      kneeR: td * Math.abs(p.kneeR),
    };
  }
  const s = b.seed;
  const per = 96 + hash2(s, 7) * 24;
  const idleScale = clamp(1 - Math.abs(p.spin) * 2, 0, 1);
  const br = Math.sin((f / per) * Math.PI * 2 + s) * p.breathAmp;
  const br2 = Math.sin((f / per) * Math.PI * 2 + s - 0.5) * p.breathAmp;
  const sway = (Math.sin(f / 47 + s * 2) * 1.6 + Math.sin(f / 113 + s) * 1.4) * idleScale;
  const hip0 = { x: p.x + sway, y: p.y + Math.sin(f / 71 + s) * 0.8 * idleScale };
  const chest0 = {
    x: hip0.x + Math.sin(p.lean) * b.torso,
    y: hip0.y - Math.cos(p.lean) * b.torso - br * 2.2,
  };
  const mid0 = {
    x: (hip0.x + chest0.x) / 2 - p.turn * p.hunch,
    y: (hip0.y + chest0.y) / 2 + Math.abs(p.hunch) * 0.15,
  };
  const narrow = 1 - 0.52 * Math.abs(p.turn);
  const shY = chest0.y + 13 - p.shrug - br * 1.8;
  const shW = b.sh * narrow * (1 - 0.22 * p.fwd) * (1 + br * 0.025);
  const shL0 = { x: chest0.x - shW + p.turn * p.fwd * 10, y: shY + Math.sin(f / 83 + s) * 1.1 + 1.4 };
  const shR0 = { x: chest0.x + shW + p.turn * p.fwd * 10, y: shY - 1 };

  const faceDir = clamp(p.headTurn, -1, 1);
  const ha0 =
    p.lean * 0.58 +
    p.headRoll +
    (Math.sin(f / 39 + s) * 0.016 + Math.sin(f / 91 + 2 * s) * 0.02) * idleScale;
  const up = b.neck + b.headR * 0.93;
  const head0 = {
    x: chest0.x + Math.sin(ha0) * up + faceDir * (5 + p.fwd * 10),
    y:
      chest0.y -
      Math.cos(ha0) * up +
      Math.max(0, p.headPitch) * b.headR * 0.42 -
      br2 * 1.1 -
      p.shrug * 0.25 +
      p.fwd * 3.5,
  };
  const hpW = b.hipW * narrow;
  const hipL0 = { x: hip0.x - hpW, y: hip0.y };
  const hipR0 = { x: hip0.x + hpW, y: hip0.y };
  const [kL0, fL0] = ik(hipL0, p.footL, b.thigh, b.shin, p.kneeL);
  const [kR0, fR0] = ik(hipR0, p.footR, b.thigh, b.shin, p.kneeR);

  const hand = (sh: V, rel: V, abs: Pose["absL"], dr: number) => {
    let t = {
      x: sh.x + rel.x + Math.sin(f / 53 + s + dr) * 2 * idleScale,
      y: sh.y + rel.y + Math.sin(f / 67 + s * 3 + dr) * 1.6 * idleScale,
    };
    if (abs) t = { x: lerp(t.x, abs.x, abs.w), y: lerp(t.y, abs.y, abs.w) };
    return t;
  };
  const [eL0, hL0] = ik(shL0, hand(shL0, p.handL, p.absL, 0), b.uArm, b.fArm, p.elbowL);
  const [eR0, hR0] = ik(shR0, hand(shR0, p.handR, p.absR, 2.1), b.uArm, b.fArm, p.elbowR);

  const pivot = { x: hip0.x, y: hip0.y - b.torso * 0.35 };
  const X = (pt: V) => xformPt(pt, pivot, p.spin, p.squashX, p.squashY);
  return {
    hip: X(hip0),
    hipL: X(hipL0),
    hipR: X(hipR0),
    mid: X(mid0),
    chest: X(chest0),
    shL: X(shL0),
    shR: X(shR0),
    head: X(head0),
    ha: ha0 + p.spin,
    kL: X(kL0),
    fL: X(fL0),
    kR: X(kR0),
    fR: X(fR0),
    eL: X(eL0),
    hL: X(hL0),
    eR: X(eR0),
    hR: X(hR0),
    br,
    faceDir,
  };
};

export type Skel = ReturnType<typeof solve>;

const n = (v: number) => v.toFixed(1);
const P = (...pts: V[]) => "M" + pts.map((pt) => `${n(pt.x)} ${n(pt.y)}`).join(" L");

export const Figure: React.FC<{
  b: Build;
  p: Pose;
  f: number;
  face?: "full" | "dots" | "none";
  color?: string;
  opacity?: number;
  shadow?: number;
  armsBehind?: boolean;
  ghost?: boolean;
  flashWhite?: boolean;
}> = ({
  b,
  p,
  f,
  face = "full",
  color,
  opacity = 1,
  shadow = 1,
  armsBehind,
  ghost = false,
  flashWhite = false,
}) => {
  const k = solve(b, p, f);
  const col = flashWhite ? "#FFFFFF" : (color ?? b.c.color);
  const outCol = flashWhite ? (color ?? b.c.color) : OUTLINE;
  const w = b.w;
  const o = ghost ? 0 : Math.max(2.6, w * 0.2);

  const dirL = Math.abs(p.turn) > 0.22 ? Math.sign(p.turn) : -0.8;
  const dirR = Math.abs(p.turn) > 0.22 ? Math.sign(p.turn) : 0.9;
  const foot = (a: V, dir: number) => {
    const dx = dir * w * 0.78 * Math.cos(p.spin);
    const dy = dir * w * 0.78 * Math.sin(p.spin) + Math.cos(p.spin);
    return P(a, { x: a.x + dx, y: a.y + dy });
  };
  const legL = P(k.hipL, k.kL, k.fL) + " " + foot(k.fL, dirL);
  const legR = P(k.hipR, k.kR, k.fR) + " " + foot(k.fR, dirR);
  const spine = `M${n(k.hip.x)} ${n(k.hip.y)} Q${n(k.mid.x)} ${n(k.mid.y)} ${n(k.chest.x)} ${n(k.chest.y + 6)}`;
  const yoke = `M${n(k.shL.x)} ${n(k.shL.y)} Q${n(k.chest.x)} ${n(k.chest.y - 2)} ${n(k.shR.x)} ${n(k.shR.y)}`;
  const neck = P(k.chest, k.head);
  const st = (d: string, c: string, sw: number) => <path d={d} fill="none" stroke={c} strokeWidth={sw} />;

  const body: [string, number][] = [
    ...(p.legsFront ? [] : ([[legL, w], [legR, w * 1.02]] as [string, number][])),
    [spine, w * 1.55],
    [yoke, w * 1.05],
    [neck, w * 0.85],
  ];

  const arm = (sh: V, e: V, h: V) => {
    const a = { x: lerp(sh.x, e.x, 0.45), y: lerp(sh.y, e.y, 0.45) };
    return (
      <g>
        {!ghost && st(P(a, e, h), outCol, w * 0.82 + o * 2)}
        {!ghost && <circle cx={h.x} cy={h.y} r={w * 0.52 + o} fill={outCol} />}
        {st(P(sh, e, h), col, w * 0.82)}
        <circle cx={h.x} cy={h.y} r={w * 0.52} fill={col} />
      </g>
    );
  };
  const arms = (
    <>
      {arm(k.shL, k.eL, k.hL)}
      {arm(k.shR, k.eR, k.hR)}
    </>
  );
  const leg = (h: V, kn: V, ft: V, dir: number) => {
    const a = { x: lerp(h.x, kn.x, 0.4), y: lerp(h.y, kn.y, 0.4) };
    const toe = { x: ft.x + dir * w * 0.78, y: ft.y + 1 };
    return (
      <g>
        {!ghost && st(P(a, kn, ft, toe), outCol, w + o * 2)}
        {st(P(h, kn, ft, toe), col, w)}
      </g>
    );
  };
  const legsTop = p.legsFront ? (
    <>
      {leg(k.hipL, k.kL, k.fL, dirL)}
      {leg(k.hipR, k.kR, k.fR, dirR)}
    </>
  ) : null;

  const R = b.headR;
  const open = clamp(blink(f, b.seed) * p.lid, 0.05, 1.28);
  const si = Math.floor((f + b.seed * 13) / 37);
  const jx = (hash2(b.seed, si) - 0.5) * 0.12;
  const jy = (hash2(si, b.seed) - 0.5) * 0.09;

  const theta = k.faceDir * 0.66;
  const fy = p.headPitch * R * 0.28 + R * 0.04;
  const gazeLocalX = clamp(p.eyeX - k.faceDir * 0.22 + jx, -1, 1);
  const gazeLocalY = clamp(p.eyeY + jy, -1, 1);

  const eye = (side: -1 | 1) => {
    const alpha = theta + side * 0.34;
    const ex = R * 0.82 * Math.sin(alpha);
    const foreshorten = Math.max(0.46, Math.cos(alpha));
    const ey = fy + (side < 0 ? 0.7 : -0.5);
    const rx = R * 0.205 * foreshorten;
    const ry = R * 0.23 * open;
    const px = gazeLocalX * rx * 0.52;
    const py = clamp(gazeLocalY * R * 0.09, -ry * 0.48, ry * 0.48);

    if (face === "dots") {
      return (
        <ellipse
          key={side}
          cx={ex + px * 0.5}
          cy={ey + py * 0.5}
          rx={Math.max(1.8, R * 0.095 * foreshorten)}
          ry={Math.max(1.2, R * 0.115 * open)}
          fill={isDark(col) ? "#fff" : outCol}
        />
      );
    }

    const brow = side < 0 ? p.browL : p.browR;
    const sad = side < 0 ? p.sadL : p.sadR;
    const bw = R * 0.17 * foreshorten;
    const by = ey - R * 0.36 - brow * R * 0.14;
    const inner = { x: ex - side * bw * 0.88, y: by - sad * R * 0.15 };
    const outer = { x: ex + side * bw * 1.08, y: by + sad * R * 0.07 };

    return (
      <g key={side}>
        {open > 0.2 ? (
          <>
            <ellipse cx={ex} cy={ey} rx={rx} ry={ry} fill="#FFFDF8" stroke={outCol} strokeWidth={R * 0.036} />
            <circle
              cx={ex + px}
              cy={ey + py}
              r={Math.min(R * 0.105 * Math.max(0.72, foreshorten), ry * 0.85)}
              fill={outCol}
            />
            <circle
              cx={ex + px + Math.sign(k.faceDir || 1) * R * 0.025}
              cy={ey + py - R * 0.028}
              r={R * 0.026}
              fill="#FFFFFF"
              opacity={0.85}
            />
          </>
        ) : (
          <path
            d={`M${n(ex - rx)} ${n(ey)} Q${n(ex)} ${n(ey + R * 0.09)} ${n(ex + rx)} ${n(ey)}`}
            stroke={outCol}
            strokeWidth={R * 0.075}
            fill="none"
          />
        )}
        <path
          d={`M${n(inner.x)} ${n(inner.y)} Q${n(ex)} ${n(by - R * 0.07)} ${n(outer.x)} ${n(outer.y)}`}
          stroke={outCol}
          strokeWidth={R * 0.085}
          fill="none"
        />
      </g>
    );
  };

  const mx = R * 0.82 * Math.sin(theta * 0.96);
  const my = fy + R * 0.46;
  const mw = R * (0.14 + 0.06 * Math.max(0, p.smile)) * Math.max(0.6, Math.cos(theta));

  return (
    <g opacity={opacity} strokeLinecap="round" strokeLinejoin="round">
      {!ghost &&
        shadow > 0 &&
        (() => {
          const footMidY = (k.fL.y + k.fR.y) / 2;
          const air = clamp((p.ground - footMidY) / 160, 0, 0.78);
          const sx = p.legsFront ? k.hip.x : (k.fL.x + k.fR.x) / 2;
          return (
            <ellipse
              cx={sx}
              cy={p.ground + w * 0.42}
              rx={w * 3.3 * (1 - air * 0.48)}
              ry={w * 0.52 * (1 - air * 0.4)}
              fill="#141926"
              opacity={0.18 * shadow * (1 - air * 0.55)}
            />
          );
        })()}
      {armsBehind && arms}
      {!ghost && body.map(([d, sw], i) => <g key={`bo${i}`}>{st(d, outCol, sw + o * 2)}</g>)}
      {body.map(([d, sw], i) => (
        <g key={`bf${i}`}>{st(d, col, sw)}</g>
      ))}
      {legsTop}
      {p.headFront && arms}
      <g transform={`translate(${n(k.head.x)} ${n(k.head.y)}) rotate(${n((k.ha * 180) / Math.PI)})`}>
        <circle r={R + o * 0.5} fill={col} stroke={ghost ? "none" : outCol} strokeWidth={o} />
        {!ghost && (
          <ellipse
            cx={k.faceDir * R * 0.24}
            cy={-R * 0.48}
            rx={R * 0.36}
            ry={R * 0.16}
            fill="#FFFFFF"
            opacity={0.18}
          />
        )}
        {!ghost && face !== "none" && eye(-1)}
        {!ghost && face !== "none" && eye(1)}
        {!ghost && face === "full" && p.mouth > 0.06 && (
          <path
            d={`M${n(mx - mw)} ${n(my - p.smile * 2)} Q${n(mx)} ${n(my - R * 0.03)} ${n(mx + mw)} ${n(my - p.smile * 3)} Q${n(mx)} ${n(my + R * 0.34 * p.mouth + p.smile * R * 0.12)} ${n(mx - mw)} ${n(my - p.smile * 2)}Z`}
            fill="#3a1420"
            stroke={outCol}
            strokeWidth={R * 0.05}
          />
        )}
        {!ghost && face === "full" && p.mouth <= 0.06 && (
          <path
            d={`M${n(mx - mw * 0.8)} ${n(my - p.smile * R * 0.05)} Q${n(mx)} ${n(my + p.smile * R * 0.15)} ${n(mx + mw * 0.8)} ${n(my - p.smile * R * 0.09)}`}
            stroke={outCol}
            strokeWidth={R * 0.065}
            fill="none"
          />
        )}
      </g>
      {!armsBehind && !p.headFront && arms}
    </g>
  );
};

const isDark = (hex: string) => {
  const v = parseInt(hex.slice(1), 16);
  return (v >> 16) * 0.3 + ((v >> 8) & 255) * 0.59 + (v & 255) * 0.11 < 80;
};
