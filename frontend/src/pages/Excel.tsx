import { useCallback, useRef, useState, type DragEvent } from "react";
import { useApi } from "../api";
import { int, mzn, mznFull, day } from "../format";
import { FAMILY } from "../theme";
import type { Source } from "../api";
import { Figure, Icon } from "../components/ui";
import { highlight } from "../components/ReportDrawer";

type Issue = { level: "error" | "warning"; sheet: string; row: number | null; column: string | null; message: string };
type Check = {
  file: string;
  ready: boolean;
  errors: Issue[];
  warnings: Issue[];
  error_count: number;
  warning_count: number;
  summary: {
    code?: string; family?: Source; method?: string; threshold?: number; reference?: string; institution?: string; submission_date?: string;
    transactions?: number; total_mzn?: number; accounts?: number; customers?: number; period_start?: string; period_end?: string;
  };
  transactions: { row: number; id: string; date: string; account: string; holder: string; kind: string; amount: number; counterparty: string }[];
  xml_valid: boolean;
  xml_errors: string[];
  xml_preview: string;
  xml_lines: number;
  filename: string;
};
type Spec = {
  sheets: { name: string; what: string; columns: { title: string; need: string; hint: string }[] }[];
  codes: { code: string; family: Source; method: string; threshold: number }[];
};
type Tab = "errors" | "warnings" | "transactions" | "xml";

export function Excel() {
  const spec = useApi<Spec>("/api/excel/spec").data;
  const [file, setFile] = useState<File | null>(null);
  const [check, setCheck] = useState<Check | null>(null);
  const [busy, setBusy] = useState(false);
  const [fail, setFail] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("errors");
  const [drag, setDrag] = useState(false);
  const [sheet, setSheet] = useState("Transactions");
  const input = useRef<HTMLInputElement>(null);

  const run = useCallback(async (f: File) => {
    setFile(f);
    setBusy(true);
    setFail(null);
    try {
      const body = new FormData();
      body.append("file", f);
      const r = await fetch("/api/excel/check", { method: "POST", body });
      const j = await r.json();
      if (!r.ok) throw new Error(j.detail ?? "The file could not be checked.");
      const c = j as Check;
      setCheck(c);
      setTab(c.error_count ? "errors" : c.warning_count ? "warnings" : "xml");
    } catch (e) {
      setCheck(null);
      setFail(e instanceof Error ? e.message : "The file could not be checked.");
    } finally {
      setBusy(false);
    }
  }, []);

  const download = async () => {
    if (!file || !check) return;
    const body = new FormData();
    body.append("file", file);
    const r = await fetch("/api/excel/xml", { method: "POST", body });
    if (!r.ok) {
      const j = await r.json().catch(() => ({}));
      setFail(j.detail ?? "The XML could not be built.");
      return;
    }
    const url = URL.createObjectURL(await r.blob());
    const a = document.createElement("a");
    a.href = url;
    a.download = check.filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setDrag(false);
    const f = e.dataTransfer.files?.[0];
    if (f) run(f);
  };

  const s = check?.summary;
  const fam = s?.family;
  const sheetSpec = spec?.sheets.find((x) => x.name === sheet);

  return (
    <>
      <div className="page-head">
        <div>
          <h1 className="page-title">Generate a report from Excel</h1>
          <p className="page-sub">For transactions that don't come from the core system, or a report you need to put together by hand. Fill in the template, upload it, and Kairos Lex checks every row, builds the goAML 5 XML and validates it against the official schema.</p>
        </div>
      </div>

      <section className="section">
        <ol className="steps">
          <li><div className="k">1</div><h3>Download the template</h3><p>One workbook makes one goAML report. The filled sample shows a daily split cash report.</p></li>
          <li><div className="k">2</div><h3>Fill in four sheets</h3><p>Report, Customers, Accounts and Transactions. Each customer is entered once and referred to by ID.</p></li>
          <li><div className="k">3</div><h3>Upload and check</h3><p>Every problem is listed by sheet, row and column. Errors block the XML; warnings are yours to judge.</p></li>
          <li><div className="k">4</div><h3>Download the XML</h3><p>Only once it is valid against goAML schema 5.0.2, ready to submit to GIFIM.</p></li>
        </ol>
        <div className="xl-actions">
          <a className="btn gold" href="/api/excel/template" download><Icon name="sheet" size={16} /> Download template</a>
          <a className="btn" href="/api/excel/template?sample=1" download><Icon name="download" size={16} /> Download filled sample</a>
        </div>
      </section>

      <section className="section">
        <div className="section-head"><div>
          <h2 className="section-title">Upload your workbook</h2>
          <p className="section-note">Excel workbook (.xlsx), up to 5 MB. The file is checked in memory and not stored.</p>
        </div></div>

        <label
          className={`dropzone${drag ? " over" : ""}${busy ? " busy" : ""}`}
          onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
          onDragLeave={() => setDrag(false)}
          onDrop={onDrop}
        >
          <input
            ref={input}
            type="file"
            accept=".xlsx,.xlsm,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            className="sr-only"
            onChange={(e) => { const f = e.target.files?.[0]; if (f) run(f); e.target.value = ""; }}
          />
          <Icon name="upload" size={26} stroke={1.3} />
          {busy ? (
            <span>Checking {file?.name}…</span>
          ) : file ? (
            <span><b>{file.name}</b>. Drop a new version here, or <u>choose another file</u>.</span>
          ) : (
            <span>Drop the workbook here, or <u>choose a file</u>.</span>
          )}
        </label>
        {file && !busy && (
          <div className="xl-recheck"><button className="linkbtn" onClick={() => run(file)}>Check {file.name} again</button><span className="muted">after saving changes in Excel, choose it again so the browser reads the new version.</span></div>
        )}
        {fail && <div className="callout" role="alert">{fail}</div>}
      </section>

      {check && s && (
        <section className="section" aria-live="polite">
          <div className="xl-verdict">
            {check.ready ? (
              <>
                <div className="valid"><Icon name="shield" size={20} /> Ready. {s.reference} is valid against goAML schema 5.0.2.</div>
                <button className="btn gold" onClick={download}><Icon name="download" size={16} /> Download XML</button>
              </>
            ) : (
              <div className="xl-blocked"><Icon name="x" size={18} /> {check.error_count === 1 ? "1 error" : `${int(check.error_count)} errors`} to fix before the XML can be built.{check.warning_count > 0 && <span className="muted"> {int(check.warning_count)} {check.warning_count === 1 ? "warning" : "warnings"} to review.</span>}</div>
            )}
          </div>

          {s.transactions ? (
            <div className="figures" style={{ marginBottom: 28 }}>
              <Figure value={int(s.transactions)} label="Transactions" hint={`${mzn(s.total_mzn ?? 0)} in total`} />
              <Figure value={s.code ?? "–"} label={s.method ?? "Report code"} hint={fam ? <span className="fam"><span className="swatch" style={{ background: FAMILY[fam].color }} />{FAMILY[fam].label}, threshold {mzn(s.threshold ?? 0)}</span> : undefined} />
              <Figure value={int(s.accounts ?? 0)} label={s.accounts === 1 ? "Account" : "Accounts"} hint={`${int(s.customers ?? 0)} customers on the sheet`} />
              <Figure value={s.period_start === s.period_end ? day(s.period_start!) : `${day(s.period_start!)} – ${day(s.period_end!)}`} label="Transaction dates" hint={`Submission ${day(s.submission_date!)}`} />
            </div>
          ) : null}

          <div className="tabs" role="tablist">
            {([
              ["errors", "Errors", check.error_count],
              ["warnings", "Warnings", check.warning_count],
              ["transactions", "Transactions", check.transactions.length],
              ["xml", "XML", check.xml_lines],
            ] as [Tab, string, number][]).map(([k, label, n]) => (
              <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)} disabled={k === "xml" && !check.xml_lines}>
                {label} <span className="n">{int(n)}</span>
              </button>
            ))}
          </div>

          {(tab === "errors" || tab === "warnings") && <Issues items={tab === "errors" ? check.errors : check.warnings} level={tab === "errors" ? "error" : "warning"} />}

          {tab === "transactions" && (
            check.transactions.length ? (
              <div className="table-wrap">
                <table className="t">
                  <thead><tr><th>Row</th><th>Transaction</th><th>Date</th><th>Account</th><th>Type</th><th>Counterparty or handled by</th><th className="r">Amount</th></tr></thead>
                  <tbody>
                    {check.transactions.map((t) => (
                      <tr key={t.id}>
                        <td className="muted">{t.row}</td>
                        <td className="code">{t.id}</td>
                        <td>{day(t.date)}</td>
                        <td><div className="code">{t.account}</div><div className="muted" style={{ fontSize: 12.5 }}>{t.holder}</div></td>
                        <td>{t.kind}</td>
                        <td className="muted">{t.counterparty || "–"}</td>
                        <td className="r">{mznFull(t.amount)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : <div className="empty">No transaction could be read yet. Fix the errors and check again.</div>
          )}

          {tab === "xml" && check.xml_lines > 0 && (
            <>
              <div className="section-head" style={{ marginBottom: 12 }}>
                <div className="muted" style={{ fontSize: 14 }}>{check.filename}{check.xml_lines > 160 ? `, first 160 of ${int(check.xml_lines)} lines` : ""}</div>
                {check.xml_valid ? <div className="valid"><Icon name="check" size={16} /> Valid against goAML schema 5.0.2</div> : <div className="invalid">Not valid against the schema</div>}
              </div>
              {check.xml_errors.length > 0 && <div className="callout">{check.xml_errors.join(" · ")}</div>}
              <div className="xml" tabIndex={0} aria-label="XML preview">{highlight(check.xml_preview)}</div>
            </>
          )}
        </section>
      )}

      <section className="section">
        <div className="section-head"><div>
          <h2 className="section-title">What goes in each sheet</h2>
          <p className="section-note">Gold column titles in the workbook are required on every row. The others are required only where the second row says so, such as Individuals, Companies, Cash or Transfers.</p>
        </div></div>
        <div className="tabs" role="tablist">
          {spec?.sheets.map((x) => (
            <button key={x.name} role="tab" aria-selected={sheet === x.name} onClick={() => setSheet(x.name)}>{x.name} <span className="n">{x.columns.length}</span></button>
          ))}
        </div>
        {sheetSpec && (
          <>
            <p className="muted" style={{ margin: "0 0 14px", fontSize: 14 }}>{sheetSpec.what}</p>
            <div className="table-wrap">
              <table className="t">
                <thead><tr><th>{sheet === "Report" ? "Field" : "Column"}</th><th>Needed for</th><th>Guidance</th></tr></thead>
                <tbody>
                  {sheetSpec.columns.map((c) => (
                    <tr key={c.title}>
                      <td style={{ color: c.need === "Required" ? "var(--gold-light)" : undefined, whiteSpace: "nowrap" }}>{c.title}</td>
                      <td className="muted" style={{ whiteSpace: "nowrap" }}>{c.need === "Required" ? "Every row" : c.need}</td>
                      <td className="muted">{c.hint || "–"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>
    </>
  );
}

function Issues({ items, level }: { items: Issue[]; level: "error" | "warning" }) {
  if (!items.length) {
    return <div className="empty">{level === "error" ? "No errors. Every row has what goAML needs." : "No warnings. The transactions fit the report code's threshold logic."}</div>;
  }
  return (
    <div className="table-wrap">
      <table className="t">
        <thead><tr><th>Sheet</th><th className="r">Row</th><th>Column</th><th>What to check</th></tr></thead>
        <tbody>
          {items.map((i, n) => (
            <tr key={n}>
              <td style={{ whiteSpace: "nowrap" }}>
                <span className={`issue ${i.level}`}><Icon name={i.level === "error" ? "x" : "warn"} size={15} /> {i.sheet}</span>
              </td>
              <td className="r muted">{i.row ?? "–"}</td>
              <td className="muted" style={{ whiteSpace: "nowrap" }}>{i.column ?? "–"}</td>
              <td>{i.message}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
