import { useState } from "react";
import type { Source } from "../api";
import { int, pct } from "../format";
import { FAMILY, SOURCES } from "../theme";
import { TipBox, TipRow, useWidth, type Tip } from "./core";

export type FlowCounts = { flagged: number; in_report: number; held: number; accepted: number; with_fiu: number; ready: number };

type Band = { y0: number; y1: number };
type Ribbon = { key: string; src: Source; from: string; to: string; value: number; a: Band; b: Band; x0: number; x1: number };

const OUT_NODES = [
  { key: "accepted", label: "Accepted by the FIU", color: "#46c95b" },
  { key: "with_fiu", label: "With the FIU", color: "#c4cdd8" },
  { key: "ready", label: "Ready to submit", color: "#e8c97a" },
] as const;

/**
 * Every flagged transaction, followed to where it is now: into a report (and on to the FIU)
 * or held for missing data. Ribbons are coloured by report family; widths are linear.
 */
export function Flow({ by, sources }: { by: Record<string, FlowCounts>; sources: Source[] }) {
  const [ref, w] = useWidth<HTMLDivElement>(900);
  const [tip, setTip] = useState<Tip>(null);
  const [hover, setHover] = useState<string | null>(null);

  const fams = SOURCES.filter((s) => sources.includes(s) && by[s]);
  const tot = (k: keyof FlowCounts) => fams.reduce((a, s) => a + (by[s]?.[k] ?? 0), 0);
  const flagged = tot("flagged");
  if (!flagged) return <div className="empty">No transactions were flagged in this period.</div>;

  const narrow = w < 640;
  const H = narrow ? 300 : 340;
  const nodeW = 12;
  const labelW = narrow ? 0 : 190;
  const x0 = 0;
  const x1 = Math.round((w - labelW - nodeW) * 0.46);
  const x2 = w - labelW - nodeW;
  const gap1 = 30, gap2 = 14;
  const usable = H - gap1 - 8;
  const k = usable / flagged;

  // Column 0: flagged, stacked by family
  let y = 0;
  const col0: Record<string, Band> = {};
  fams.forEach((s) => {
    const h = by[s].flagged * k;
    col0[s] = { y0: y, y1: y + h };
    y += h;
  });

  // Column 1: in a report / held
  const inH = tot("in_report") * k;
  const heldH = tot("held") * k;
  const inNode: Band = { y0: 0, y1: inH };
  const heldNode: Band = { y0: inH + gap1, y1: inH + gap1 + heldH };

  // Column 2: outcomes of the reported ones
  const outNodes: Record<string, Band> = {};
  let y2 = 0;
  OUT_NODES.forEach((n) => {
    const h = tot(n.key) * k;
    outNodes[n.key] = { y0: y2, y1: y2 + h };
    y2 += h + (h > 0 ? gap2 : 0);
  });

  const ribbons: Ribbon[] = [];
  // flagged -> in report / held, per family (stacked in family order inside each target)
  const inCursor = { v: inNode.y0 }, heldCursor = { v: heldNode.y0 };
  fams.forEach((s) => {
    const src = col0[s];
    const inV = by[s].in_report * k, heldV = by[s].held * k;
    if (inV > 0) {
      ribbons.push({ key: `${s}-in`, src: s, from: "Flagged", to: "In a report", value: by[s].in_report, a: { y0: src.y0, y1: src.y0 + inV }, b: { y0: inCursor.v, y1: inCursor.v + inV }, x0: x0 + nodeW, x1 });
      inCursor.v += inV;
    }
    if (heldV > 0) {
      ribbons.push({ key: `${s}-held`, src: s, from: "Flagged", to: "Held for missing data", value: by[s].held, a: { y0: src.y0 + inV, y1: src.y1 }, b: { y0: heldCursor.v, y1: heldCursor.v + heldV }, x0: x0 + nodeW, x1 });
      heldCursor.v += heldV;
    }
  });
  // in report -> outcomes, per family
  const outCursor: Record<string, number> = Object.fromEntries(OUT_NODES.map((n) => [n.key, outNodes[n.key].y0]));
  let inOut = inNode.y0;
  fams.forEach((s) => {
    OUT_NODES.forEach((n) => {
      const v = (by[s][n.key] ?? 0) * k;
      if (v <= 0) return;
      ribbons.push({ key: `${s}-${n.key}`, src: s, from: "In a report", to: n.label, value: by[s][n.key], a: { y0: inOut, y1: inOut + v }, b: { y0: outCursor[n.key], y1: outCursor[n.key] + v }, x0: x1 + nodeW, x1: x2 });
      inOut += v;
      outCursor[n.key] += v;
    });
  });

  const path = (r: Ribbon) => {
    const mx = (r.x0 + r.x1) / 2;
    return `M${r.x0},${r.a.y0}C${mx},${r.a.y0} ${mx},${r.b.y0} ${r.x1},${r.b.y0}L${r.x1},${r.b.y1}C${mx},${r.b.y1} ${mx},${r.a.y1} ${r.x0},${r.a.y1}Z`;
  };

  const show = (r: Ribbon, e: React.MouseEvent) => {
    const box = (e.currentTarget as SVGElement).ownerSVGElement!.getBoundingClientRect();
    const famTotal = r.from === "Flagged" ? by[r.src].flagged : by[r.src].in_report;
    setHover(r.key);
    setTip({
      x: e.clientX - box.left, y: e.clientY - box.top,
      content: (
        <>
          <div className="tt">{r.from} → {r.to}</div>
          <TipRow color={FAMILY[r.src].color} label={`${FAMILY[r.src].label} (${r.src})`} value={int(r.value)} />
          <TipRow label={`Share of ${r.from === "Flagged" ? "flagged" : "reported"}`} value={pct(r.value / famTotal)} />
        </>
      ),
    });
  };

  const nodeLabel = (x: number, b: Band, title: string, n: number, color: string, anchor: "start" | "end" = "start", dy = 0) => {
    const cy = Math.max(14, (b.y0 + b.y1) / 2) + dy;
    return (
      <g>
        <text x={x} y={cy - 4} textAnchor={anchor} fill="#f0f4f8" fontSize={narrow ? 13 : 14.5} fontFamily="var(--font-sans)">{title}</text>
        <text x={x} y={cy + 15} textAnchor={anchor} fill={color} fontSize={narrow ? 13 : 14} fontFamily="var(--font-sans)">{int(n)} <tspan fill="#8a9bb0">({pct(n / flagged)})</tspan></text>
      </g>
    );
  };

  return (
    <div className="chart" ref={ref} onMouseLeave={() => { setTip(null); setHover(null); }}>
      <div className="legend" style={{ marginBottom: 14 }}>
        {fams.map((s) => <span key={s}><span className="swatch" style={{ background: FAMILY[s].color }} />{FAMILY[s].label} ({s}) {int(by[s].flagged)} flagged</span>)}
      </div>
      <svg width={w} height={H + 10} role="img" aria-label={`${int(flagged)} flagged transactions: ${int(tot("in_report"))} in a report, ${int(tot("held"))} held for missing data. Of the reported, ${int(tot("accepted"))} accepted by the FIU, ${int(tot("with_fiu"))} with the FIU, ${int(tot("ready"))} ready to submit.`}>
        <g>
          {ribbons.map((r) => (
            <path
              key={r.key}
              d={path(r)}
              fill={FAMILY[r.src].color}
              opacity={hover ? (hover === r.key ? 0.78 : 0.14) : r.to.startsWith("Held") ? 0.6 : 0.36}
              style={{ transition: "opacity .15s" }}
              onMouseMove={(e) => show(r, e)}
            />
          ))}
        </g>
        {/* nodes */}
        {fams.map((s) => (
          <rect key={s} x={x0} y={col0[s].y0} width={nodeW} height={Math.max(1, col0[s].y1 - col0[s].y0 - 2)} fill={FAMILY[s].color} rx={2} />
        ))}
        <rect x={x1} y={inNode.y0} width={nodeW} height={Math.max(1, inNode.y1 - inNode.y0)} fill="#c4cdd8" rx={2} />
        <rect x={x1} y={heldNode.y0} width={nodeW} height={Math.max(2, heldNode.y1 - heldNode.y0)} fill="#f18a59" rx={2} />
        {OUT_NODES.map((n) => outNodes[n.key].y1 - outNodes[n.key].y0 > 0 && (
          <rect key={n.key} x={x2} y={outNodes[n.key].y0} width={nodeW} height={Math.max(2, outNodes[n.key].y1 - outNodes[n.key].y0)} fill={n.color} rx={2} />
        ))}
        {/* labels */}
        {!narrow && nodeLabel(x1 + nodeW + 12, inNode, "In a report", tot("in_report"), "#c4cdd8", "start", -Math.max(0, (inNode.y1 - inNode.y0) / 2 - 22))}
        {nodeLabel(x1 + nodeW + 12, heldNode, "Held for missing data", tot("held"), "#f18a59", "start", 6)}
        {!narrow && (() => {
          // Spread outcome labels so small neighbours never collide (min 40px apart)
          const items = OUT_NODES.filter((n) => tot(n.key) > 0).map((n) => ({ n, cy: Math.max(14, (outNodes[n.key].y0 + outNodes[n.key].y1) / 2) }));
          for (let i = 1; i < items.length; i++) items[i].cy = Math.max(items[i].cy, items[i - 1].cy + 40);
          return items.map(({ n, cy }) => {
            const b = outNodes[n.key];
            const mid = (b.y0 + b.y1) / 2;
            return <g key={n.key}>{nodeLabel(x2 + nodeW + 12, { y0: cy, y1: cy }, n.label, tot(n.key), n.color)}{Math.abs(cy - mid) > 6 && <line x1={x2 + nodeW + 2} x2={x2 + nodeW + 9} y1={mid} y2={cy - 4} stroke="#2d3f55" />}</g>;
          });
        })()}
      </svg>
      {narrow && (
        <div className="legend" style={{ marginTop: 10 }}>
          {OUT_NODES.map((n) => <span key={n.key}><span className="swatch" style={{ background: n.color }} />{n.label} {int(tot(n.key))}</span>)}
        </div>
      )}
      <TipBox tip={tip} width={w} />
    </div>
  );
}
