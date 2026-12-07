export interface V {
  x: number;
  y: number;
}

export interface CharDef {
  id: string;
  arch: string;
  color: string;
  accent: string;
  head: number;
  height: number;
  shoulder: number;
  arm: number;
  leg: number;
  stance: number;
  lean: number;
}

export interface Build {
  c: CharDef;
  headR: number;
  thigh: number;
  shin: number;
  torso: number;
  neck: number;
  uArm: number;
  fArm: number;
  sh: number;
  hipW: number;
  stance: number;
  w: number;
  seed: number;
}

export interface Pose {
  x: number;
  y: number;
  ground: number;
  lean: number;
  hunch: number;
  turn: number;
  headTurn: number;
  headPitch: number;
  headRoll: number;
  shrug: number;
  fwd: number;
  spin: number;
  squashX: number;
  squashY: number;
  footL: V;
  footR: V;
  kneeL: number;
  kneeR: number;
  handL: V;
  handR: V;
  absL?: { x: number; y: number; w: number };
  absR?: { x: number; y: number; w: number };
  elbowL: number;
  elbowR: number;
  eyeX: number;
  eyeY: number;
  lid: number;
  browL: number;
  browR: number;
  sadL: number;
  sadR: number;
  smile: number;
  mouth: number;
  breathAmp: number;
  legsFront?: boolean;
  headFront?: boolean;
}

export interface HitstopDef {
  at: number;
  dur: number;
  power: number;
  flash: boolean;
  cx: number;
  cy: number;
}

export interface Gait {
  t0: number;
  x0: number;
  x1: number;
  step: number;
  dur: number;
  lift: number;
  bob: number;
}

export interface Walk {
  x: number;
  fa: number;
  fb: number;
  la: number;
  lb: number;
  bob: number;
  amt: number;
  swing: number;
  dir: 1 | -1;
  end: number;
}
