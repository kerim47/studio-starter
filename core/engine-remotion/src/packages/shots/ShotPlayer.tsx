import React, { useMemo } from "react";
import { AbsoluteFill, Img, useCurrentFrame, useVideoConfig } from "remotion";
import { buildHits, cameraAt, SfxCue, Shot } from "./motion";

export interface ShotPlayerProps {
  shots: readonly Shot[];
  sfx: readonly SfxCue[];
  flashAt?: readonly number[]; // seconds
  // Per shot index: content glued to the picture (drawn in image coordinates, moves with the camera).
  overlays?: Readonly<Record<number, React.ReactNode>>;
}

export const ShotPlayer: React.FC<ShotPlayerProps> = ({ shots, sfx, flashAt = [], overlays }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const hits = useMemo(() => buildHits(sfx, fps), [sfx, fps]);

  let index = 0;
  for (let i = 0; i < shots.length; i += 1) {
    if (frame >= Math.round(shots[i].start * fps)) index = i;
  }
  const shot = shots[index];
  const cam = cameraAt(frame, fps, shot, index, hits, flashAt, width, height);

  return (
    <AbsoluteFill style={{ backgroundColor: "#000", overflow: "hidden" }}>
      <AbsoluteFill
        style={{
          transform: `translate(${cam.x.toFixed(2)}px, ${cam.y.toFixed(2)}px) scale(${cam.scale.toFixed(4)})`,
          filter: cam.blur ? `blur(${cam.blur}px)` : undefined,
        }}
      >
        <Img key={index} src={shot.src} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        {overlays?.[index]}
      </AbsoluteFill>
      {cam.flash > 0 && <AbsoluteFill style={{ backgroundColor: "#FFF", opacity: cam.flash }} />}
    </AbsoluteFill>
  );
};
