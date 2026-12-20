import { useState } from "react";
import type { Source } from "../api";
import { day, int, mzn, pct, weekday } from "../format";
import { FAMILY, GOLD_RAMP, SOURCES } from "../theme";
import { barTop, ticks, TipBox, TipRow, useWidth, type Tip } from "./core";

/* ------------------------------------------------ weekly flagged amount, stacked by family */
export type WeekRow = { week: string } & Record<Source, number> & Record<`${Source}_n`, number>;

export function WeeklyBars({ data, sources }: { data: WeekRow[]; sources: Source[] }) {
  const [ref, w] = useWidth<HTMLDivElement>(800);
  const [tip, setTip] = useState<Tip>(null);
  const [hi, setHi] = useState<number | null>(null);
  const fams = SOURCES.filter((s) => sources.includes(s));
  const H = 260, m = { t: 10, r: 6, b: 26, l: 62 };
  const iw = w - m.l - m.r, ih = H - m.t - m.b;
  const totals = data.map((d) => fams.reduce((a, s) => a + d[s], 0));
  const tk = ticks(Math.max(...totals, 1));
  const max = tk[tk.length - 1];
  const step = iw / data.length;
  const bw = Math.max(3, Math.min(28, step * 0.62));
  const y = (v: number) => m.t + ih - (v / max) * ih;
  const labelEvery = Math.ceil(data.length / Math.max(2, Math.floor(iw / 70)));

  return (
    <div className="chart" ref={ref} onMouseLeave={() => { setTip(null); setHi(null); }}>
      {fams.length > 1 && (
        <div className="legend">{fams.map((s) => <span key={s}><span className="swatch" style={{ background: FAMILY[s].color }} />{FAMILY[s].label} ({s})</span>)}</div>
      )}
      <svg width={w} height={H} role="img" aria-label="Flagged amount per week by report family">
        <g className="axis">
          {tk.map((t) => (
            <g key={t}>
              <line className="grid-line" x1={m.l} x2={w - m.r} y1={y(t)} y2={y(t)} />
              <text x={m.l - 10} y={y(t) + 4} textAnchor="end">{t === 0 ? "0" : mzn(t, false)}</text>
            </g>
          ))}
          {data.map((d, i) => i % labelEvery === 0 && (
            <text key={d.week} x={m.l + i * step + step / 2} y={H - 6} textAnchor="middle">{day(d.week)}</text>
          ))}
        </g>
        {data.map((d, i) => {
          const x = m.l + i * step + (step - bw) / 2;
          let acc = 0;
          const segs = fams.filter((s) => d[s] > 0);
          return (
            <g key={d.week} opacity={hi === null || hi === i ? 1 : 0.45}>
              {segs.map((s, j) => {
                const y0 = y(acc + d[s]);
                const h = y(acc) - y0;
                acc += d[s];
                const top = j === segs.length - 1;
                const gap = j > 0 ? 2 : 0;
                return top
                  ? <path key={s} d={barTop(x, y0, bw, Math.max(0, h - gap))} fill={FAMILY[s].color} />
                  : <rect key={s} x={x} y={y0} width={bw} height={Math.max(0, h - gap)} fill={FAMILY[s].color} />;
              })}
              <rect
                x={m.l + i * step} y={m.t} width={step} height={ih} fill="transparent"
                onMouseMove={(e) => {
                  const box = (e.currentTarget as SVGElement).ownerSVGElement!.getBoundingClientRect();
                  setHi(i);
                  setTip({
                    x: e.clientX - box.left, y: e.clientY - box.top,
                    content: (
                      <>
                        <div className="tt">Week of {day(d.week, true)}</div>
                        {fams.map((s) => <TipRow key={s} color={FAMILY[s].color} label={`${FAMILY[s].label}`} value={`${mzn(d[s])} · ${int(d[`${s}_n`])}`} />)}
                        <div style={{ borderTop: "1px solid var(--steel)", margin: "6px 0 4px" }} />
                        <TipRow label="Total flagged" value={mzn(totals[i])} />
                      </>
                    ),
                  });
                }}
              />
            </g>
          );
        })}
      </svg>
      <TipBox tip={tip} width={w} />
    </div>
  );
}

/* ------------------------------------------------ where split amounts sit against the line */
export function NearThreshold({ bins }: { bins: { from: number; to: number; txns: number }[] }) {
  const [ref, w] = useWidth<HTMLDivElement>(700);
  const [tip, setTip] = useState<Tip>(null);
  const [hi, setHi] = useState<number | null>(null);
  const H = 250, m = { t: 22, r: 10, b: 30, l: 44 };
  const iw = w - m.l - m.r, ih = H - m.t - m.b;
  const tk = ticks(Math.max(...bins.map((b) => b.txns), 1));
  const max = tk[tk.length - 1];
  const step = iw / bins.length;
  const bw = step - 2;
  const y = (v: number) => m.t + ih - (v / max) * ih;
  const total = bins.reduce((a, b) => a + b.txns, 0);
  return (
    <div className="chart" ref={ref} onMouseLeave={() => { setTip(null); setHi(null); }}>
      <svg width={w} height={H} role="img" aria-label="Split transactions by size as a share of the reporting threshold">
        <g className="axis">
          {tk.map((t) => (
            <g key={t}>
              <line className="grid-line" x1={m.l} x2={w - m.r} y1={y(t)} y2={y(t)} />
              <text x={m.l - 10} y={y(t) + 4} textAnchor="end">{int(t)}</text>
            </g>
          ))}
          {[0, 25, 50, 75, 100].map((p) => (
            <text key={p} x={m.l + (p / 100) * iw} y={H - 8} textAnchor={p === 0 ? "start" : p === 100 ? "end" : "middle"}>{p}%</text>
          ))}
        </g>
        {bins.map((b, i) => {
          const x = m.l + i * step + 1;
          const v = y(b.txns);
          const shade = b.from >= 80 ? "#c9a84c" : "#5e4c25";
          return (
            <g key={b.from} opacity={hi === null || hi === i ? 1 : 0.5}>
              <path d={barTop(x, v, bw, m.t + ih - v)} fill={shade} />
              <rect x={m.l + i * step} y={m.t} width={step} height={ih} fill="transparent"
                onMouseMove={(e) => {
                  const box = (e.currentTarget as SVGElement).ownerSVGElement!.getBoundingClientRect();
                  setHi(i);
                  setTip({ x: e.clientX - box.left, y: e.clientY - box.top, content: (<><div className="tt">{b.from}–{b.to}% of the threshold</div><TipRow label="Transactions" value={int(b.txns)} /><TipRow label="Share" value={pct(total ? b.txns / total : 0)} /></>) });
                }} />
            </g>
          );
        })}
        <line x1={w - m.r} x2={w - m.r} y1={m.t - 14} y2={m.t + ih} stroke="#f0f4f8" strokeDasharray="3 4" />
        <text x={w - m.r - 6} y={m.t - 6} textAnchor="end" fill="#f0f4f8" fontSize={12.5}>Reporting threshold</text>
      </svg>
      <TipBox tip={tip} width={w} />
    </div>
  );
}

/* ------------------------------------------------ calendar of flagged transactions */
export function Calendar({ days }: { days: { day: string; txns: number }[] }) {
  const [ref, w] = useWidth<HTMLDivElement>(700);
  const [tip, setTip] = useState<Tip>(null);
  if (!days.length) return null;
  // group into Mon-Fri weeks
  const weeks: { start: string; cells: ({ day: string; txns: number } | null)[] }[] = [];
  days.forEach((d) => {
    const wd = new Date(d.day + "T12:00:00").getDay() - 1; // 0 = Monday
    if (!weeks.length || wd === 0 || weeks[weeks.length - 1].cells[wd] !== null) {
      weeks.push({ start: d.day, cells: [null, null, null, null, null] });
    }
    weeks[weeks.length - 1].cells[wd] = d;
  });
  const max = Math.max(...days.map((d) => d.txns), 1);
  const lw = 34;
  const cell = Math.max(8, Math.min(26, (w - lw) / weeks.length - 3));
  const gapC = 3;
  const H = 5 * (cell + gapC) + 26;
  const color = (v: number) => (v === 0 ? "#141c2b" : GOLD_RAMP[Math.min(GOLD_RAMP.length - 1, 1 + Math.floor((v / max) * (GOLD_RAMP.length - 1.001)))]);
  let lastMonth = "";
  return (
    <div className="chart" ref={ref} onMouseLeave={() => setTip(null)}>
      <svg width={w} height={H} role="img" aria-label="Flagged transactions per business day">
        {["Mon", "Tue", "Wed", "Thu", "Fri"].map((d, i) => (
          <text key={d} x={0} y={i * (cell + gapC) + cell / 2 + 4} fill="#8a9bb0" fontSize={11.5}>{d}</text>
        ))}
        {weeks.map((wk, wi) => {
          const m = wk.start.slice(5, 7);
          const showM = m !== lastMonth;
          lastMonth = m;
          return (
            <g key={wk.start}>
              {showM && <text x={lw + wi * (cell + gapC)} y={H - 6} fill="#8a9bb0" fontSize={11.5}>{day(wk.start).split(" ")[1]}</text>}
              {wk.cells.map((c, ci) => c && (
                <rect key={c.day} x={lw + wi * (cell + gapC)} y={ci * (cell + gapC)} width={cell} height={cell} rx={2} fill={color(c.txns)}
                  onMouseMove={(e) => {
                    const box = (e.currentTarget as SVGElement).ownerSVGElement!.getBoundingClientRect();
                    setTip({ x: e.clientX - box.left, y: e.clientY - box.top, content: (<><div className="tt">{weekday(c.day)}</div><TipRow label="Flagged transactions" value={int(c.txns)} /></>) });
                  }} />
              ))}
            </g>
          );
        })}
      </svg>
      <div className="legend" style={{ marginTop: 6, alignItems: "center" }}>
        <span>Fewer</span>
        {GOLD_RAMP.slice(1).map((c) => <span key={c} className="swatch" style={{ background: c, width: 14, height: 10 }} />)}
        <span>More</span>
      </div>
      <TipBox tip={tip} width={w} />
    </div>
  );
}

/* ------------------------------------------------ how one flag was raised: running total vs line */
export function RunningTotal({ txns, threshold, color }: { txns: { id: string; day: string; amount_mzn: number; direction: string }[]; threshold: number; color: string }) {
  const [ref, w] = useWidth<HTMLDivElement>(700);
  const [tip, setTip] = useState<Tip>(null);
  const H = 230, m = { t: 26, r: 16, b: 28, l: 60 };
  const iw = w - m.l - m.r, ih = H - m.t - m.b;
  let run = 0;
  const pts = txns.map((t) => ({ ...t, run: (run += t.amount_mzn) }));
  const tk = ticks(Math.max(run, threshold) * 1.05);
  const max = tk[tk.length - 1];
  const n = pts.length;
  const x = (i: number) => m.l + (n === 1 ? iw / 2 : (i / (n - 1)) * iw);
  const y = (v: number) => m.t + ih - (v / max) * ih;
  const crossIdx = pts.findIndex((p) => p.run >= threshold);
  let d = `M${x(0)},${y(0)}`;
  pts.forEach((p, i) => { d += `V${y(p.run)}`; if (i < n - 1) d += `H${x(i + 1)}`; });
  return (
    <div className="chart" ref={ref} onMouseLeave={() => setTip(null)}>
      <svg width={w} height={H} role="img" aria-label={`Running total of ${n} transactions against the ${mzn(threshold)} threshold`}>
        <g className="axis">
          {tk.map((t) => (
            <g key={t}>
              <line className="grid-line" x1={m.l} x2={w - m.r} y1={y(t)} y2={y(t)} />
              <text x={m.l - 10} y={y(t) + 4} textAnchor="end">{t === 0 ? "0" : mzn(t, false)}</text>
            </g>
          ))}
        </g>
        <line x1={m.l} x2={w - m.r} y1={y(threshold)} y2={y(threshold)} stroke="#f0f4f8" strokeDasharray="3 4" />
        <text x={w - m.r} y={y(threshold) - 7} textAnchor="end" fill="#f0f4f8" fontSize={12.5}>Threshold {mzn(threshold)}</text>
        <path d={d} fill="none" stroke={color} strokeWidth={2} />
        {pts.map((p, i) => (
          <g key={p.id}>
            <circle cx={x(i)} cy={y(p.run)} r={i === crossIdx ? 6 : 4.5} fill={i === crossIdx ? "#f0f4f8" : color} stroke="#080a0f" strokeWidth={2} />
            <circle cx={x(i)} cy={y(p.run)} r={14} fill="transparent"
              onMouseMove={(e) => {
                const box = (e.currentTarget as SVGElement).ownerSVGElement!.getBoundingClientRect();
                setTip({ x: e.clientX - box.left, y: e.clientY - box.top, content: (<><div className="tt">{weekday(p.day)}</div><TipRow label={p.direction === "IN" ? "Deposit / credit" : "Withdrawal / debit"} value={mzn(p.amount_mzn)} /><TipRow label="Running total" value={mzn(p.run)} /></>) });
              }} />
          </g>
        ))}
        <text x={x(0)} y={H - 8} fill="#8a9bb0" fontSize={11.5} textAnchor={n === 1 ? "middle" : "start"}>{day(pts[0].day)}</text>
        {n > 1 && <text x={x(n - 1)} y={H - 8} fill="#8a9bb0" fontSize={11.5} textAnchor="end">{day(pts[n - 1].day)}</text>}
      </svg>
      <TipBox tip={tip} width={w} />
    </div>
  );
}

/* ------------------------------------------------ horizontal bar list (HTML) */
export function HBars({ rows, color = "#c9a84c", format = int }: { rows: { label: React.ReactNode; value: number; note?: React.ReactNode; color?: string }[]; color?: string; format?: (n: number) => string }) {
  const max = Math.max(...rows.map((r) => r.value), 1);
  return (
    <div className="hbars">
      {rows.map((r, i) => (
        <div className="hbar" key={i}>
          <div>{r.label}{r.note && <div style={{ color: "var(--silver)", fontSize: 12.5 }}>{r.note}</div>}</div>
          <div className="track"><div className="fill" style={{ width: `${Math.max(1.5, (r.value / max) * 100)}%`, background: r.color ?? color }} /></div>
          <div className="val">{format(r.value)}</div>
        </div>
      ))}
    </div>
  );
}
