import { useApi } from "../api";
import { int } from "../format";
import { FAMILY } from "../theme";
import type { Source } from "../api";

type Rules = { sources: { key: Source; label: string; what: string; single: number; structured: number; codes: Record<string, string> }[] };

export function HowItWorks() {
  const { data } = useApi<Rules>("/api/rules");
  return (
    <>
      <div className="page-head">
        <div>
          <h1 className="page-title">How the reporting works</h1>
          <p className="page-sub">The rules Kairos Lex applies every business day, in plain language. Thresholds and report codes follow the GIFIM goAML 5 specification.</p>
        </div>
      </div>

      <section className="section">
        <div className="section-head"><div>
          <h2 className="section-title">Three report families</h2>
          <p className="section-note">Each source of transactions has its own threshold and its own goAML report codes.</p>
        </div></div>
        <div className="table-wrap">
          <table className="t">
            <thead><tr><th>Family</th><th>What is counted</th><th className="r">Threshold</th><th>Single</th><th>Daily</th><th>Weekly</th><th>Monthly</th></tr></thead>
            <tbody>
              {data?.sources.map((s) => (
                <tr key={s.key}>
                  <td><span className="fam"><span className="swatch" style={{ background: FAMILY[s.key].color }} />{s.label}</span></td>
                  <td className="muted">{s.what}</td>
                  <td className="r">MZN {int(s.single)}</td>
                  {["SINGLE", "DAILY", "WEEKLY", "MONTHLY"].map((f) => <td key={f} className="code">{s.codes[f]}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="section">
        <div className="section-head"><div>
          <h2 className="section-title">The daily run, in order</h2>
          <p className="section-note">Each step only sees what the steps before it did not catch, so no transaction is counted twice.</p>
        </div></div>
        <ol className="steps">
          <li><div className="k">1</div><h3>Single transactions</h3><p>Any transaction at or above its family's threshold is reported for that day.</p></li>
          <li><div className="k">2</div><h3>Split over a day</h3><p>Smaller transactions on one account are summed. Two or more that reach the threshold together are flagged.</p></li>
          <li><div className="k">3</div><h3>Split over a week</h3><p>On Fridays, what the daily check did not flag is summed again from Monday to Friday.</p></li>
          <li><div className="k">4</div><h3>Split over a month</h3><p>On the last business day, what is left of the month is summed one final time.</p></li>
        </ol>
      </section>

      <section className="section grid g-2e">
        <div className="prose">
          <h2 className="section-title" style={{ marginBottom: 12 }}>Missing data is never invented</h2>
          <p>If a flagged transaction is missing a fact that goAML requires, such as a birth date, a nationality, a tax number or the beneficiary bank's BIC, it is held back instead of being filled with a guess.</p>
          <p>The report still goes out on time with every complete transaction. The held ones are listed with exactly what is missing, and leave in a follow-up report for the same period as soon as the record is completed.</p>
        </div>
        <div className="prose">
          <h2 className="section-title" style={{ marginBottom: 12 }}>Every file checked before it leaves</h2>
          <p>Each report is validated against the official goAML 5.0.2 schema before submission. A file that does not pass is not produced.</p>
          <p>Reports move from ready to submit, to with the FIU, to accepted. If the FIU rejects one, it is corrected and resubmitted with a reference to the rejected file.</p>
        </div>
      </section>

      <section className="section">
        <div className="callout info" style={{ marginBottom: 0 }}>
          This is a demonstration of Kairos Lex. Kairos Bank Mozambique S.A. is fictional, and every customer, account and transaction shown is generated. In production, Kairos Lex runs inside the institution's own environment, on its own data.
        </div>
      </section>
    </>
  );
}
