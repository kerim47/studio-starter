import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { SAFE_ZONE_9_16 } from "./SafeZoneGuide";

export interface TimedWord {
  word: string;
  start: number;
  end: number;
}

export interface WordCaptionsProps {
  words: readonly TimedWord[];
  maxWordsPerLine?: number;
  highlightColor?: string;
  baseColor?: string;
  fontFamily?: string;
  fontSize?: number;
  wordGapPx?: number;
  attribution?: string;
  subtitle?: string;
  textStyle?: React.CSSProperties;
  attributionStyle?: React.CSSProperties;
}

export const WordCaptions: React.FC<WordCaptionsProps> = ({
  words,
  maxWordsPerLine = 5,
  highlightColor = "#FFC83D",
  baseColor = "#FFFFFF",
  fontFamily = "sans-serif",
  fontSize = 54,
  wordGapPx = 14,
  attribution,
  subtitle,
  textStyle,
  attributionStyle,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / Math.max(1, fps);

  const activeIndex = words.findIndex((w) => t >= w.start && t <= w.end);
  if (activeIndex < 0) return null;

  const chunkStart = Math.floor(activeIndex / maxWordsPerLine) * maxWordsPerLine;
  const lineWords = words.slice(chunkStart, chunkStart + maxWordsPerLine);

  return (
    <div
      style={{
        position: "absolute",
        left: SAFE_ZONE_9_16.left + 16,
        right: SAFE_ZONE_9_16.right + 16,
        bottom: SAFE_ZONE_9_16.bottom + 28,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: "12px",
      }}
    >
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          columnGap: `${Math.max(8, wordGapPx)}px`,
          rowGap: "6px",
          fontFamily,
          fontWeight: 800,
          fontSize,
          lineHeight: 1.25,
          textAlign: "center",
          textShadow: "0 4px 12px rgba(0, 0, 0, 0.85)",
          ...textStyle,
        }}
      >
        {lineWords.map((w, idx) => {
          const globalIdx = chunkStart + idx;
          const isActive = globalIdx === activeIndex;
          return (
            <span
              key={`${globalIdx}-${w.word}`}
              style={{
                color: isActive ? highlightColor : baseColor,
                textShadow: isActive ? `0 0 18px ${highlightColor}66` : undefined,
              }}
            >
              {w.word}
            </span>
          );
        })}
      </div>
      {(attribution || subtitle) && (
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: "4px",
            fontFamily,
            color: "#D1D5DB",
            textAlign: "center",
          }}
        >
          {attribution && (
            <span style={{ fontSize: 22, letterSpacing: "0.14em", textTransform: "uppercase", ...attributionStyle }}>
              {attribution}
            </span>
          )}
          {subtitle && (
            <span style={{ fontSize: 20, fontStyle: "italic", color: "#F59E0B" }}>{subtitle}</span>
          )}
        </div>
      )}
    </div>
  );
};
