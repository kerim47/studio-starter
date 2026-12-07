import React, { useMemo } from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { WordCaptions } from "../captions/WordCaptions";

export interface SpokenWord {
  word: string;
  start: number;
  end: number;
  who: string;
  line: string;
}

const MAX_WORDS = 4;
const HOLD_SEC = 0.25;

// 2-4 word blocks that never cross a line (speaker) boundary and prefer to break at punctuation.
export const buildBlocks = (words: readonly SpokenWord[]): SpokenWord[][] => {
  const lines: SpokenWord[][] = [];
  for (const w of words) {
    const last = lines[lines.length - 1];
    if (last && last[0].line === w.line) last.push(w);
    else lines.push([w]);
  }
  const blocks: SpokenWord[][] = [];
  for (let rest of lines) {
    while (rest.length > MAX_WORDS) {
      const punct = [4, 3, 2].find((k) => /[,.!?…]$/.test(rest[k - 1].word) && rest.length - k >= 2);
      const k = punct ?? Math.min(3, Math.ceil(rest.length / 2));
      blocks.push(rest.slice(0, k));
      rest = rest.slice(k);
    }
    blocks.push(rest);
  }
  // Starts are left untouched (never light before the audio); only ends are stretched to avoid flicker.
  return blocks.map((block, b) =>
    block.map((w, i) => {
      const isLast = i === block.length - 1;
      const nextStart = isLast ? blocks[b + 1]?.[0].start ?? Infinity : block[i + 1].start;
      const end = isLast ? Math.min(w.end + HOLD_SEC, nextStart - 1e-4) : nextStart - 1e-4;
      return { ...w, end };
    }),
  );
};

export interface BlockCaptionsProps {
  words: readonly SpokenWord[];
  speakerLabels: Readonly<Record<string, string>>;
  lang: string;
  fontFamily: string;
  highlightColor: string;
}

export const BlockCaptions: React.FC<BlockCaptionsProps> = ({ words, speakerLabels, lang, fontFamily, highlightColor }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const blocks = useMemo(() => buildBlocks(words), [words]);
  const t = frame / fps;
  const block = blocks.find((b) => t >= b[0].start && t <= b[b.length - 1].end);
  if (!block) return null;

  return (
    <AbsoluteFill lang={lang}>
      <WordCaptions
        words={block}
        maxWordsPerLine={MAX_WORDS}
        fontFamily={fontFamily}
        fontSize={68}
        wordGapPx={20}
        highlightColor={highlightColor}
        attribution={speakerLabels[block[0].who] ?? block[0].who}
        textStyle={{ WebkitTextStroke: "12px #111", paintOrder: "stroke fill" }}
        attributionStyle={{
          fontSize: 30,
          fontWeight: 700,
          color: "#FFF",
          background: "rgba(17, 17, 17, 0.82)",
          borderRadius: 12,
          padding: "4px 18px",
        }}
      />
    </AbsoluteFill>
  );
};
