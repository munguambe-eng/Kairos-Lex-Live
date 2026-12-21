import { useApi, type ReportRow } from "../api";
import type { Nav } from "../App";
import { day, FREQ_LABEL, int, mzn, mznFull, periodLabel } from "../format";
import { FAMILY } from "../theme";
import { Drawer, Icon, Skeleton, Status } from "./ui";

type Detail = ReportRow & {
  source_label: string; threshold: number; replaced_by: string | null;
  xml: { valid: boolean; errors: string[]; bytes: number; lines: number; preview: string };
  transactions: { id: string; day: string; customer: string; cif: string; acid: string; account: string; channel: string; direction: string; amount_mzn: number; counterparty: string | null; country: string | null; was_held: boolean }[];
};

export function highlight(xml: string) {
  // Minimal XML colouring: tags and values
  return xml.split("\n").map((line, i) => {
    const parts = line.split(/(<[^>]+>)/g).filter(Boolean);
    return (
      <div key={i}>
        {parts.map((p, j) => (p.startsWith("<") ? <span key={j} className="tg">{p}</span> : <span key={j} className={p.trim() ? "vl" : undefined}>{p}</span>))}
      </div>
    );
  });
}

export function ReportDrawer({ id, onClose, nav }: { id: string; onClose: () => void; nav: Nav }) {
  const { data: d, error } = useApi<Detail>(`/api/reports/${encodeURIComponent(id)}`);
  return (
    <Drawer
      onClose={onClose}
      kicker={<span className="ref">{id}</span>}
      title={d ? `${FAMILY[d.source].label}, ${FREQ_LABEL[d.frequency].toLowerCase()}` : "Loading report"}
      actions={d && <a className="btn gold" href={`/api/reports/${encodeURIComponent(id)}/xml`} download><Icon name="download" size={16} /> Download XML</a>}
    >
      {error && <div className="callout">This report could not be loaded ({error}).</div>}
      {!d ? <Skeleton h={300} /> : (
        <>
          {d.status === "REJECTED" && (
            <div className="callout">
              {d.reason}.{" "}
              {d.replaced_by && <>Corrected and resubmitted as <button className="linkbtn" onClick={() => nav.openReport(d.replaced_by!)}>{d.replaced_by}</button>.</>}
            </div>
          )}
          {d.replaces && (
            <div className="callout info">Resubmission of rejected report <button className="linkbtn" onClick={() => nav.openReport(d.replaces!)}>{d.replaces}</button>.</div>
          )}
          {d.follow_up && (
            <div className="callout info">Follow-up report: these transactions were held until their missing data was completed, then reported for the same period.</div>
          )}
          <dl className="facts">
            <div><dt>Status</dt><dd><Status value={d.status} /></dd></div>
            <div><dt>Period</dt><dd>{periodLabel(d.frequency, d.period_start, d.period_end, d.period)}</dd></div>
            <div><dt>goAML report code</dt><dd className="code">{d.code}</dd></div>
            <div><dt>Generated</dt><dd>{day(d.generated_on, true)}</dd></div>
            <div><dt>Transactions</dt><dd>{int(d.txns)} from {int(d.customers)} {d.customers === 1 ? "customer" : "customers"}</dd></div>
            <div><dt>Total</dt><dd>{mznFull(d.total_mzn)}</dd></div>
            <div><dt>Threshold</dt><dd>{mzn(d.threshold)}</dd></div>
          </dl>

          <h3 className="section-title" style={{ fontSize: 22, marginBottom: 12 }}>Transactions</h3>
          <div className="table-wrap" style={{ marginBottom: 30 }}>
            <table className="t">
              <thead><tr><th>Date</th><th>Customer</th><th>Channel</th><th className="r">Amount</th></tr></thead>
              <tbody>
                {d.transactions.map((t) => (
                  <tr key={t.id} className="clickable" tabIndex={0} onClick={() => nav.openAccount(t.acid)} onKeyDown={(e) => e.key === "Enter" && nav.openAccount(t.acid)}>
                    <td className="muted">{day(t.day)}</td>
                    <td>{t.customer}<div className="muted code" style={{ fontSize: 11.5 }}>{t.account}</div></td>
                    <td className="muted">{t.channel}{t.direction === "IN" ? ", in" : ", out"}{t.country && t.country !== "MZ" ? ` (${t.country})` : ""}{t.was_held ? <div style={{ color: "var(--serious)", fontSize: 12.5 }}>Was held for missing data</div> : null}</td>
                    <td className="r">{mznFull(t.amount_mzn)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap", marginBottom: 12 }}>
            <h3 className="section-title" style={{ fontSize: 22 }}>goAML XML</h3>
            {d.xml.valid
              ? <span className="valid"><Icon name="shield" /> Valid against goAML schema 5.0.2</span>
              : <span className="valid invalid"><Icon name="x" /> {d.xml.errors.length} schema errors</span>}
          </div>
          <div className="xml" tabIndex={0} aria-label="XML preview">{highlight(d.xml.preview)}</div>
          <p className="section-note">{d.xml.lines > 140 ? `First 140 of ${int(d.xml.lines)} lines. ` : ""}{(d.xml.bytes / 1024).toFixed(1)} KB. Download the file for the complete report.</p>
        </>
      )}
    </Drawer>
  );
}
