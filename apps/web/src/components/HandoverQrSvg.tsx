"use client";

import React from "react";

/**
 * Zero-dependency deterministic 2D handover visual matrix SVG (with QR finder corners)
 * representing the incident reference and pre-arrival clinical payload offline.
 */
export function HandoverQrSvg({ value, size = 84 }: { value: string; size?: number }) {
  const n = 21;
  const cells: boolean[][] = Array.from({ length: n }, () => Array(n).fill(false));

  const placeFinder = (r0: number, c0: number) => {
    for (let r = 0; r < 7; r++) {
      for (let c = 0; c < 7; c++) {
        const border = r === 0 || r === 6 || c === 0 || c === 6;
        const inner = r >= 2 && r <= 4 && c >= 2 && c <= 4;
        cells[r0 + r][c0 + c] = border || inner;
      }
    }
  };
  placeFinder(0, 0);
  placeFinder(0, n - 7);
  placeFinder(n - 7, 0);

  // Deterministic bit stream from handover payload
  let seed = 2166136261;
  for (let i = 0; i < value.length; i++) {
    seed ^= value.charCodeAt(i);
    seed = Math.imul(seed, 16777619);
  }
  for (let r = 0; r < n; r++) {
    for (let c = 0; c < n; c++) {
      const inFinder =
        (r < 8 && c < 8) || (r < 8 && c >= n - 8) || (r >= n - 8 && c < 8);
      if (inFinder) continue;
      if (r === 6 || c === 6) {
        cells[r][c] = (r + c) % 2 === 0;
        continue;
      }
      seed ^= (r * 31 + c * 17) & 0xff;
      seed = Math.imul(seed, 16777619) >>> 0;
      cells[r][c] = (seed & 1) === 1;
    }
  }

  return (
    <svg
      width={size}
      height={size}
      viewBox={`0 0 ${n + 2} ${n + 2}`}
      role="img"
      aria-label={`Pre-arrival clinical handover visual code for ${value.slice(0, 24)}`}
      className="rounded border border-slate-300 bg-white shrink-0"
    >
      <rect width={n + 2} height={n + 2} fill="#ffffff" />
      {cells.map((row, r) =>
        row.map((on, c) =>
          on ? <rect key={`${r}-${c}`} x={c + 1} y={r + 1} width={1} height={1} fill="#0f172a" /> : null
        )
      )}
    </svg>
  );
}
