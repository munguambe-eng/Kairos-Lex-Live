import { qs, useApi, type Filters, type ReportRow, type Source } from "../api";
import type { Nav } from "../App";
import { Flow, type FlowCounts } from "../charts/Flow";
import { WeeklyBars, type WeekRow } from "../charts/Charts";
import { day, FREQ_LABEL, int, mzn, pct } from "../format";
import { FAMILY, SOURCES } from "../theme";
import { ErrorNote, Family, Figure, Skeleton, Status } from "../components/ui";

type OverviewData = {
  kpis: {
    flagged_txns: number; flagged_amount: number; customers_flagged: number; accounts_flagged: number; reports: number;
    reports_accepted: number; reports_with_fiu: number; reports_ready: number; reports_rejected: number; follow_ups: number;
    held_txns: number; held_amount: number; pct_reported: number; xsd_valid: number;
  };
  flow: { evaluated: number; flagged: number; flagged_amount: number; evaluated_amount: number };
  flow_by_source: Record<string, FlowCounts>;
  series: WeekRow[];
  by_frequency: Record<string, Record<string, number>>;
  recent_reports: ReportRow[];
};

export function Overview({ f, nav }: { f: Filters; nav: Nav }) {
  const { data, error } = useApi<OverviewData>(`/api/overview${qs({ period: f.period, source: f.source })}`);
  const sources: Source[] = f.source === "ALL" ? SOURCES : [f.source];
  const periodText = f.period === "30d" ? "the last 30 days" : f.period === "90d" ? "the last 90 days" : "since 1 July";

  return (
    <>
      <div className="page-head">
        <div>
          <h1 className="page-title">Reporting overview</h1>
          <p className="page-sub">Every transaction flagged for the FIU (GIFIM) in {periodText}, followed to where it is now.</p>
        </div>
      </div>
      {error && <ErrorNote message={error} />}
      {!data ? <Skeleton h={420} /> : (
        <>
          <section className="section" aria-labelledby="flow-h">
            <h2 id="flow-h" className="sr-only">From flagged to reported</h2>
            <Funnel evaluated={data.flow.evaluated} flagged={data.flow.flagged} amount={data.flow.flagged_amount} />
            <div style={{ marginTop: 26 }}>
              <Flow by={data.flow_by_source} sources={sources} />
            </div>
          </section>

          <div className="figures" style={{ marginBottom: 8 }}>
            <Figure value={int(data.kpis.flagged_txns)} label="Transactions flagged" hint={`${mzn(data.kpis.flagged_amount)} across ${int(data.kpis.customers_flagged)} customers`} />
            <Figure value={pct(data.kpis.pct_reported)} label="Already in a report" hint="The rest wait for missing data" />
            <Figure value={int(data.kpis.held_txns)} label="Held for missing data" hint={<button className="linkbtn" onClick={() => nav.go("held")}>{mzn(data.kpis.held_amount)}, see what to fix</button>} />
            <Figure value={int(data.kpis.reports)} label="Reports produced" hint={`${int(data.kpis.xsd_valid)} valid against goAML 5.0.2`} />
          </div>

          <section className="section grid g-2" style={{ alignItems: "start" }}>
            <div>
              <div className="section-head">
                <div>
                  <h2 className="section-title">Flagged amount each week</h2>
                  <p className="section-note">Single and split transactions together, by report family.</p>
                </div>
              </div>
              <WeeklyBars data={data.series} sources={sources} />
            </div>
            <div>
              <div className="section-head">
                <div>
                  <h2 className="section-title">How they were caught</h2>
                  <p className="section-note">Flagged transactions by detection method.</p>
                </div>
              </div>
              <MethodTable byFreq={data.by_frequency} />
              <p className="section-note" style={{ marginTop: 14 }}>
                Split activity is checked daily, then weekly, then monthly. A transaction caught by a shorter window is never counted again.{" "}
                <button className="linkbtn" onClick={() => nav.go("rules")}>How the rules work</button>
              </p>
            </div>
          </section>

          <section className="section">
            <div className="section-head">
              <div>
                <h2 className="section-title">Latest reports</h2>
                <p className="section-note">
                  {int(data.kpis.reports_ready)} ready to submit, {int(data.kpis.reports_with_fiu)} with the FIU, {int(data.kpis.reports_accepted)} accepted, {int(data.kpis.reports_rejected)} rejected and resubmitted.
                </p>
              </div>
              <button className="btn" onClick={() => nav.go("reports")}>All reports</button>
            </div>
            <ReportTable rows={data.recent_reports} onOpen={nav.openReport} />
          </section>
        </>
      )}
    </>
  );
}

function Funnel({ evaluated, flagged, amount }: { evaluated: number; flagged: number; amount: number }) {
  const share = evaluated ? flagged / evaluated : 0;
  return (
    <div>
      <p style={{ margin: "0 0 12px", fontSize: 17, color: "var(--mist)", maxWidth: "70ch" }}>
        <span className="lining" style={{ fontFamily: "var(--font-display)", fontSize: 30, color: "var(--cloud)" }}>{int(evaluated)}</span> transactions were checked against the thresholds.{" "}
        <span className="lining" style={{ fontFamily: "var(--font-display)", fontSize: 30, color: "var(--gold-light)" }}>{int(flagged)}</span> of them ({pct(share)}, {mzn(amount)}) must be reported.
      </p>
      <div style={{ height: 6, background: "var(--slate)", borderRadius: 3, overflow: "hidden" }} aria-hidden="true">
        <div style={{ width: `${Math.max(0.5, share * 100)}%`, height: "100%", background: "var(--gold)" }} />
      </div>
    </div>
  );
}

function MethodTable({ byFreq }: { byFreq: Record<string, Record<string, number>> }) {
  const fams = Object.keys(byFreq) as Source[];
  const freqs = ["SINGLE", "DAILY", "WEEKLY", "MONTHLY"];
  return (
    <div className="table-wrap">
      <table className="t">
        <thead>
          <tr><th>Method</th>{fams.map((s) => <th key={s} className="r"><Family source={s} /></th>)}</tr>
        </thead>
        <tbody>
          {freqs.map((fq) => (
            <tr key={fq}>
              <td>{FREQ_LABEL[fq]}</td>
              {fams.map((s) => <td key={s} className="r">{byFreq[s][fq] ? int(byFreq[s][fq]) : <span className="muted">–</span>}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ReportTable({ rows, onOpen }: { rows: ReportRow[]; onOpen: (id: string) => void }) {
  if (!rows.length) return <div className="empty">No reports match these filters.</div>;
  return (
    <div className="table-wrap">
      <table className="t">
        <thead>
          <tr>
            <th>Report</th><th>Family</th><th>Method</th><th>Generated</th><th className="r">Transactions</th><th className="r">Amount</th><th>Status</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id} className="clickable" tabIndex={0} onClick={() => onOpen(r.id)} onKeyDown={(e) => e.key === "Enter" && onOpen(r.id)}>
              <td><span className="ref">{r.id}</span>{r.replaces && <div className="muted" style={{ fontSize: 12.5 }}>Resubmission</div>}{r.follow_up && <div className="muted" style={{ fontSize: 12.5 }}>Follow-up for completed data</div>}</td>
              <td><span className="fam"><span className="swatch" style={{ background: FAMILY[r.source].color }} />{FAMILY[r.source].label}</span></td>
              <td className="muted">{FREQ_LABEL[r.frequency]}</td>
              <td className="muted">{day(r.generated_on, true)}</td>
              <td className="r">{int(r.txns)}</td>
              <td className="r">{mzn(r.total_mzn)}</td>
              <td><Status value={r.status} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
