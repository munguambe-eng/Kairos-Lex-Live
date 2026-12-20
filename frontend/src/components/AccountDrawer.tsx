import { useEffect, useState } from "react";
import { useApi, type Source } from "../api";
import type { Nav } from "../App";
import { RunningTotal } from "../charts/Charts";
import { FREQ_LABEL, int, mzn, periodLabel } from "../format";
import { FAMILY } from "../theme";
import { Drawer, Family, Skeleton, Status } from "./ui";

type Flag = {
  id: string; source: Source; frequency: string; period: string; start: string; end: string; threshold: number; total: number;
  report_id: string | null; status: string; txns: { id: string; day: string; amount_mzn: number; direction: string; channel: string }[];
};
type Acc = { acid: string; account: string; currency: string; branch: string; customer: { cif: string; name: string; kind: string; sector: string | null }; flags: Flag[] };

export function AccountDrawer({ acid, onClose, nav }: { acid: string; onClose: () => void; nav: Nav }) {
  const { data: a, error } = useApi<Acc>(`/api/accounts/${acid}?period=all`);
  const [sel, setSel] = useState<string | null>(null);
  useEffect(() => {
    if (a && !sel) setSel((a.flags.find((f) => f.frequency !== "SINGLE") ?? a.flags[0])?.id ?? null);
  }, [a, sel]);
  const flag = a?.flags.find((f) => f.id === sel);

  return (
    <Drawer onClose={onClose} kicker={a ? <span className="code">{a.account}, {a.branch}</span> : "Account"} title={a?.customer.name ?? "Loading account"}>
      {error && <div className="callout">This account could not be loaded ({error}).</div>}
      {!a ? <Skeleton h={300} /> : (
        <>
          <dl className="facts">
            <div><dt>Customer</dt><dd>{a.customer.kind === "corporate" ? `Company${a.customer.sector ? `, ${a.customer.sector.toLowerCase()}` : ""}` : "Individual"}</dd></div>
            <div><dt>Customer number</dt><dd className="code">{a.customer.cif}</dd></div>
            <div><dt>Currency</dt><dd>{a.currency}</dd></div>
            <div><dt>Flags since July</dt><dd>{int(a.flags.length)}</dd></div>
          </dl>

          {flag && (
            <>
              <h3 className="section-title" style={{ fontSize: 22 }}>How this flag was raised</h3>
              <p className="section-note" style={{ marginBottom: 14 }}>
                {FAMILY[flag.source].label}, {FREQ_LABEL[flag.frequency].toLowerCase()}, {periodLabel(flag.frequency, flag.start, flag.end, flag.period)}.{" "}
                {flag.frequency === "SINGLE"
                  ? `One transaction of ${mzn(flag.total)}, at or above the ${mzn(flag.threshold)} threshold.`
                  : `${flag.txns.length} transactions, each below the threshold, reached ${mzn(flag.total)} together.`}
              </p>
              <RunningTotal txns={flag.txns} threshold={flag.threshold} color={FAMILY[flag.source].color} />
            </>
          )}

          <h3 className="section-title" style={{ fontSize: 22, margin: "30px 0 12px" }}>All flags on this account</h3>
          <div className="table-wrap">
            <table className="t">
              <thead><tr><th>Period</th><th>Family</th><th>Method</th><th className="r">Transactions</th><th className="r">Total</th><th>Report</th></tr></thead>
              <tbody>
                {a.flags.map((f) => (
                  <tr key={f.id} className="clickable" tabIndex={0} aria-selected={f.id === sel} onClick={() => setSel(f.id)} onKeyDown={(e) => e.key === "Enter" && setSel(f.id)}
                    style={f.id === sel ? { boxShadow: "inset 2px 0 0 var(--gold)" } : undefined}>
                    <td>{periodLabel(f.frequency, f.start, f.end, f.period)}</td>
                    <td><Family source={f.source} /></td>
                    <td className="muted">{FREQ_LABEL[f.frequency]}</td>
                    <td className="r">{f.txns.length}</td>
                    <td className="r">{mzn(f.total)}</td>
                    <td>
                      {f.report_id
                        ? <button className="linkbtn" onClick={(e) => { e.stopPropagation(); nav.openReport(f.report_id!); }}>Open report</button>
                        : <Status value={f.status} />}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </Drawer>
  );
}
