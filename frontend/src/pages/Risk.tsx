import { qs, useApi, type Filters, type Source } from "../api";
import type { Nav } from "../App";
import { Calendar, HBars, NearThreshold } from "../charts/Charts";
import { int, mzn, pct } from "../format";
import { ErrorNote, Family, Figure, Skeleton } from "../components/ui";

type RiskData = {
  kpis: { flags: number; repeat_accounts: number; structured_share: number; avg_txns_per_flag: number; deposits: number; withdrawals: number; abroad_txns: number };
  near_threshold: { from: number; to: number; txns: number }[];
  top_accounts: { acid: string; account: string; customer: string; kind: string; branch: string; flags: number; amount: number; sources: Source[] }[];
  channels: { channel: string; txns: number; amount: number }[];
  calendar: { day: string; txns: number }[];
  by_branch: { branch: string; amount: number }[];
  countries: { country: string; txns: number }[];
};

const COUNTRY: Record<string, string> = { ZA: "South Africa", PT: "Portugal", AE: "United Arab Emirates", CN: "China", TZ: "Tanzania", IN: "India", DE: "Germany", ZW: "Zimbabwe", MW: "Malawi", US: "United States", MZ: "Mozambique" };

export function Risk({ f, nav }: { f: Filters; nav: Nav }) {
  const { data, error } = useApi<RiskData>(`/api/risk${qs({ period: f.period, source: f.source })}`);
  const near = data?.near_threshold ?? [];
  const nearTotal = near.reduce((a, b) => a + b.txns, 0);
  const top20 = near.filter((b) => b.from >= 80).reduce((a, b) => a + b.txns, 0);
  return (
    <>
      <div className="page-head">
        <div>
          <h1 className="page-title">Risk insights</h1>
          <p className="page-sub">Patterns behind the flags: where amounts sit against the reporting line, who keeps coming back, and through which channels.</p>
        </div>
      </div>
      {error && <ErrorNote message={error} />}
      {!data ? <Skeleton h={480} /> : (
        <>
          <div className="figures">
            <Figure value={int(data.kpis.flags)} label="Flags raised" hint={`${pct(data.kpis.structured_share)} of flagged transactions were split`} />
            <Figure value={int(data.kpis.repeat_accounts)} label="Accounts flagged more than once" />
            <Figure value={data.kpis.avg_txns_per_flag} label="Transactions per split flag" hint="On average" />
            <Figure value={int(data.kpis.abroad_txns)} label="Flagged transactions abroad" hint="Card use and SWIFT counterparties" />
          </div>

          <section className="section grid g-2" style={{ marginTop: 32 }}>
            <div>
              <div className="section-head"><div>
                <h2 className="section-title">Amounts kept just under the line</h2>
                <p className="section-note">
                  Split transactions by size, as a share of the single-transaction threshold. {nearTotal > 0 && <>{pct(top20 / nearTotal)} sit within 20% of it, the classic sign of structuring.</>}
                </p>
              </div></div>
              <NearThreshold bins={near} />
            </div>
            <div>
              <div className="section-head"><div>
                <h2 className="section-title">Channels</h2>
                <p className="section-note">Flagged amount by channel.</p>
              </div></div>
              <HBars format={(n) => mzn(n, false)} rows={data.channels.map((c) => ({ label: c.channel, note: `${int(c.txns)} ${c.txns === 1 ? "transaction" : "transactions"}`, value: c.amount }))} />
              <p className="section-note" style={{ marginTop: 18 }}>Money in {mzn(data.kpis.deposits)}, money out {mzn(data.kpis.withdrawals)}. Deposits and withdrawals count together towards the threshold.</p>
            </div>
          </section>

          <section className="section">
            <div className="section-head"><div>
              <h2 className="section-title">Accounts that keep coming back</h2>
              <p className="section-note">Most flags in the period. Open an account to see how each flag built up against the threshold.</p>
            </div></div>
            <div className="table-wrap">
              <table className="t">
                <thead><tr><th>Customer</th><th>Account</th><th>Branch</th><th>Families</th><th className="r">Flags</th><th className="r">Flagged amount</th></tr></thead>
                <tbody>
                  {data.top_accounts.map((a) => (
                    <tr key={a.acid} className="clickable" tabIndex={0} onClick={() => nav.openAccount(a.acid)} onKeyDown={(e) => e.key === "Enter" && nav.openAccount(a.acid)}>
                      <td>{a.customer}<div className="muted" style={{ fontSize: 12.5 }}>{a.kind === "corporate" ? "Company" : "Individual"}</div></td>
                      <td className="code">{a.account}</td>
                      <td className="muted">{a.branch}</td>
                      <td><span style={{ display: "inline-flex", gap: 10 }}>{a.sources.map((s) => <Family key={s} source={s} />)}</span></td>
                      <td className="r">{int(a.flags)}</td>
                      <td className="r">{mzn(a.amount)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="section grid g-2">
            <div>
              <div className="section-head"><div>
                <h2 className="section-title">Flagged transactions by day</h2>
                <p className="section-note">Month ends and paydays stand out.</p>
              </div></div>
              <Calendar days={data.calendar} />
            </div>
            <div>
              <div className="section-head"><div>
                <h2 className="section-title">International counterparties</h2>
                <p className="section-note">Flagged SWIFT transfers by counterparty country.</p>
              </div></div>
              {data.countries.length ? (
                <HBars color="#d9748a" rows={data.countries.map((c) => ({ label: COUNTRY[c.country] ?? c.country, value: c.txns }))} />
              ) : <div className="empty">No international transfers in this selection.</div>}
            </div>
          </section>
        </>
      )}
    </>
  );
}
