import React from "react";
import { AbsoluteFill, Composition, useCurrentFrame } from "remotion";
import { ChannelCompositions } from "./compositions/registry.gen";
import { SafeZoneGuide, WordCaptions } from "./packages/captions";
import { basePose, build, CharDef, Figure } from "./packages/rig-2d";

const SAMPLE_CHAR: CharDef = {
  id: "SAMPLE",
  arch: "classic",
  color: "#2E86AB",
  accent: "#A8DADC",
  head: 1.0,
  height: 1.0,
  shoulder: 1.0,
  arm: 1.0,
  leg: 1.0,
  stance: 1.0,
  lean: 0,
};

const SafeZoneTestScene: React.FC = () => {
  const frame = useCurrentFrame();
  const b = build(SAMPLE_CHAR, 1);
  const p = basePose(b, 500, 1280, 1);
  return (
    <AbsoluteFill style={{ backgroundColor: "#F2E8D5" }}>
      <svg width={1080} height={1920} viewBox="0 0 1080 1920">
        <Figure b={b} p={p} f={frame} />
      </svg>
      <WordCaptions
        words={[
          { word: "Ortak", start: 0, end: 1.0 },
          { word: "Güvenli", start: 1.0, end: 2.0 },
          { word: "Alan", start: 2.0, end: 3.0 },
        ]}
      />
      <SafeZoneGuide visible />
    </AbsoluteFill>
  );
};

export const RemotionRoot: React.FC = () => (
  <>
    <Composition
      id="SafeZoneTest"
      component={SafeZoneTestScene}
      durationInFrames={90}
      fps={30}
      width={1080}
      height={1920}
    />
    <ChannelCompositions />
  </>
);
