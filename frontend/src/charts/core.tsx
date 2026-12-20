import { useEffect, useRef, useState, type ReactNode } from "react";

/** Measure the width of a container so charts draw at real pixel size (crisp text, no scaling). */
export function useWidth<T extends HTMLElement>(fallback = 800) {
  const ref = useRef<T>(null);
  const [w, setW] = useState(fallback);
  useEffect(() => {
    if (!ref.current) return;
    const el = ref.current;
    const ro = new ResizeObserver(([e]) => setW(Math.max(280, Math.round(e.contentRect.width))));
    ro.observe(el);
    setW(Math.max(280, Math.round(el.getBoundingClientRect().width)));
    return () => ro.disconnect();
  }, []);
  return [ref, w] as const;
}

export type Tip = { x: number; y: number; content: ReactNode } | null;

/** Tooltip anchored inside a `.chart` container; flips to stay on screen. */
export function TipBox({ tip, width }: { tip: Tip; width: number }) {
  if (!tip) return null;
  const left = tip.x > width - 220 ? tip.x - 200 : tip.x + 14;
  return (
    <div className="tip" style={{ left: Math.max(0, left), top: Math.max(0, tip.y - 10) }} role="status">
      {tip.content}
    </div>
  );
}

export function TipRow({ color, label, value }: { color?: string; label: ReactNode; value: ReactNode }) {
  return (
    <div className="row">
      <span>{color && <span className="swatch" style={{ background: color }} />}{label}</span>
      <span>{value}</span>
    </div>
  );
}

/** "Nice" ticks for a 0..max axis. */
export function ticks(max: number, count = 4): number[] {
  if (max <= 0) return [0];
  const raw = max / count;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? raw;
  const out: number[] = [];
  for (let v = 0; v <= max + step * 0.001; v += step) out.push(v);
  if (out[out.length - 1] < max) out.push(out[out.length - 1] + step);
  return out;
}

/** Path for a bar with only the data-end rounded (4px), anchored to the baseline. */
export function barTop(x: number, y: number, w: number, h: number, r = 4): string {
  if (h <= 0) return "";
  const rr = Math.min(r, h, w / 2);
  return `M${x},${y + h}V${y + rr}Q${x},${y} ${x + rr},${y}H${x + w - rr}Q${x + w},${y} ${x + w},${y + rr}V${y + h}Z`;
}
