import React from "react";

export interface OutlinedProps {
  text: string;
  x: number;
  y: number; // baseline
  size: number;
  fill: string;
  stroke: string;
  strokeWidth: number;
  fontFamily: string;
  anchor?: "start" | "middle";
}

// SVG <text> with the stroke painted under the fill (use inside an <svg>).
export const Outlined: React.FC<OutlinedProps> = ({ text, x, y, size, fill, stroke, strokeWidth, fontFamily, anchor = "middle" }) => (
  <text
    x={x}
    y={y}
    textAnchor={anchor}
    fontFamily={fontFamily}
    fontWeight={900}
    fontSize={size}
    fill={fill}
    stroke={stroke}
    strokeWidth={strokeWidth}
    strokeLinejoin="round"
    paintOrder="stroke"
  >
    {text}
  </text>
);
