import React from "react";
import { AbsoluteFill } from "remotion";

export interface SafeZoneGuideProps {
  visible?: boolean;
}

// Shared 9:16 safe window across YT Shorts, IG Reels and TikTok (docs/PLATFORMS.md).
export const SAFE_ZONE_9_16 = {
  top: 250,
  bottom: 480,
  left: 60,
  right: 150,
} as const;

export const SafeZoneGuide: React.FC<SafeZoneGuideProps> = ({ visible = true }) => {
  if (!visible) return null;
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div
        style={{
          position: "absolute",
          top: SAFE_ZONE_9_16.top,
          bottom: SAFE_ZONE_9_16.bottom,
          left: SAFE_ZONE_9_16.left,
          right: SAFE_ZONE_9_16.right,
          border: "3px dashed rgba(46, 204, 113, 0.9)",
          boxSizing: "border-box",
        }}
      />
    </AbsoluteFill>
  );
};
