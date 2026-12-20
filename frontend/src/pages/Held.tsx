import { qs, useApi, type Filters, type Source } from "../api";
import type { Nav } from "../App";
import { HBars } from "../charts/Charts";
import { int, mzn } from "../format";
import { ErrorNote, Family, Figure, Skeleton } from "../components/ui";

type HeldData = {
  kpis: { held_txns: number; held_amount: number; customers_to_fix: number; oldest_days: number; avg_days_held: number; resolved_txns: number; avg_days_to_resolve: number };
  issues: { issue: string; txns: number; amount: number; accounts: number; customers: number }[];
  aging: { bucket: string; txns: number; amount: number }[];
  by_branch: { branch: string; txns: number }[];
  customers: { cif: string; customer: string; kind: string; branch: string; issues: string[]; txns: number; amount: number; oldest_days: number; sources: Source[] }[];
};

const FIX_WHERE: Record<string, string> = {
  "Birth date missing": "Customer record (KYC)",
  "Nationality missing": "Customer record (KYC)",
  "ID document missing": "Customer record (KYC)",
  "Tax number (NUIT) missing": "Company record",
  "Signatory nationality missing": "Signatory record",
  "Signatory birth date missing": "Signatory record",
  "Beneficiary bank BIC missing": "SWIFT operations",
  "Remitter country missing": "SWIFT operations",
};

export function Held({ f }: { f: Filters; nav: Nav }) {
  const { data, error } = useApi<HeldData>(`/api/held${qs({ period: f.period, source: f.source })}`);
  return (
    <>
      <div className="page-head">
        <div>
          <h1 className="page-title">Held transactions</h1>
          <p className="page-sub">Flagged transactions that cannot be reported yet because a mandatory goAML fact is missing. Nothing is invented: each one waits until the data is completed at source, then goes out in a follow-up report.</p>
        </div>
      </div>
      {error && <ErrorNote message={error} />}
      {!data ? <Skeleton h={480} /> : data.kpis.held_txns === 0 ? (
        <div className="empty">Nothing is held for this period. Every flagged transaction is in a report.</div>
      ) : (
        <>
          <div className="figures">
            <Figure value={int(data.kpis.held_txns)} label="Transactions held" hint={mzn(data.kpis.held_amount)} />
            <Figure value={int(data.kpis.customers_to_fix)} label="Customers to fix" hint="Fixing one record releases all its transactions" />
            <Figure value={int(data.kpis.oldest_days)} unit="business days" label="Oldest hold" hint={`Average ${data.kpis.avg_days_held} days`} />
            <Figure value={int(data.kpis.resolved_txns)} label="Released after a fix" hint={`On average ${data.kpis.avg_days_to_resolve} business days later`} />
          </div>

          <section className="section grid g-2e" style={{ marginTop: 32 }}>
            <div>
              <div className="section-head"><div>
                <h2 className="section-title">What is missing</h2>
                <p className="section-note">Held transactions by missing fact. One transaction can miss more than one.</p>
              </div></div>
              <HBars color="#f18a59" rows={data.issues.map((i) => ({ label: i.issue, note: `${FIX_WHERE[i.issue] ?? ""}, ${int(i.customers)} ${i.customers === 1 ? "customer" : "customers"}`, value: i.txns }))} />
            </div>
            <div>
              <div className="section-head"><div>
                <h2 className="section-title">How long they have waited</h2>
                <p className="section-note">Business days since the transaction should have been reported.</p>
              </div></div>
              <HBars color="#f18a59" rows={data.aging.map((a) => ({ label: a.bucket, note: mzn(a.amount), value: a.txns }))} />
            </div>
          </section>

          <section className="section">
            <div className="section-head"><div>
              <h2 className="section-title">Customers to fix first</h2>
              <p className="section-note">Ordered by the longest wait. Completing these records releases the transactions in the next run.</p>
            </div></div>
            <div className="table-wrap">
              <table className="t">
                <thead><tr><th>Customer</th><th>Branch</th><th>Missing</th><th>Families</th><th className="r">Held</th><th className="r">Amount</th><th className="r">Waiting</th></tr></thead>
                <tbody>
                  {data.customers.map((c) => (
                    <tr key={c.cif}>
                      <td>{c.customer}<div className="muted code" style={{ fontSize: 11.5 }}>{c.cif}</div></td>
                      <td className="muted">{c.branch}</td>
                      <td>{c.issues.join(", ")}</td>
                      <td><span style={{ display: "inline-flex", gap: 10 }}>{c.sources.map((s) => <Family key={s} source={s} />)}</span></td>
                      <td className="r">{int(c.txns)}</td>
                      <td className="r">{mzn(c.amount)}</td>
                      <td className="r" style={{ color: c.oldest_days > 20 ? "var(--serious)" : undefined }}>{c.oldest_days} days</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </>
  );
}
