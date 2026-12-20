import { useEffect, useState } from "react";
import { qs, useApi, type Filters, type ReportRow } from "../api";
import type { Nav } from "../App";
import { int } from "../format";
import { ErrorNote, Seg, Skeleton } from "../components/ui";
import { ReportTable } from "./Overview";

type ListData = { total: number; page: number; size: number; status_counts: Record<string, number>; rows: ReportRow[] };

const TABS = [
  { key: "ALL", label: "All" },
  { key: "GENERATED", label: "Ready to submit" },
  { key: "SUBMITTED", label: "With the FIU" },
  { key: "ACCEPTED", label: "Accepted" },
  { key: "REJECTED", label: "Rejected" },
];

export function Reports({ f, nav }: { f: Filters; nav: Nav }) {
  const [status, setStatus] = useState("ALL");
  const [freq, setFreq] = useState("ALL");
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  useEffect(() => { const t = setTimeout(() => setQuery(q.trim()), 250); return () => clearTimeout(t); }, [q]);
  useEffect(() => setPage(1), [status, freq, query, f.period, f.source]);

  const { data, error } = useApi<ListData>(`/api/reports${qs({ period: f.period, source: f.source, status, frequency: freq, q: query, page, size: 20 })}`);
  const counts = data?.status_counts ?? {};
  const all = Object.values(counts).reduce((a, b) => a + b, 0);
  const pages = data ? Math.max(1, Math.ceil(data.total / data.size)) : 1;

  return (
    <>
      <div className="page-head">
        <div>
          <h1 className="page-title">Reports</h1>
          <p className="page-sub">Every goAML file Kairos Lex produced. Open one to see its transactions, check it against the schema and download the XML.</p>
        </div>
      </div>
      {error && <ErrorNote message={error} />}
      <div className="tabs" role="tablist" aria-label="Report status">
        {TABS.map((t) => (
          <button key={t.key} role="tab" aria-selected={status === t.key} onClick={() => setStatus(t.key)}>
            {t.label} <span className="n">{int(t.key === "ALL" ? all : counts[t.key] ?? 0)}</span>
          </button>
        ))}
      </div>
      <div style={{ display: "flex", gap: 14, flexWrap: "wrap", alignItems: "center", marginBottom: 16 }}>
        <Seg label="Detection method" value={freq} onChange={setFreq} options={[
          { value: "ALL", label: "Any method" }, { value: "SINGLE", label: "Single" }, { value: "DAILY", label: "Daily split" },
          { value: "WEEKLY", label: "Weekly split" }, { value: "MONTHLY", label: "Monthly split" },
        ]} />
        <label className="sr-only" htmlFor="rsearch">Search reports</label>
        <input id="rsearch" className="search" placeholder="Search by reference or customer" value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      {!data ? <Skeleton h={500} /> : (
        <>
          <ReportTable rows={data.rows} onOpen={nav.openReport} />
          <div className="pager">
            <span>{int(data.total)} reports</span>
            <button className="btn" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
            <span>Page {page} of {pages}</span>
            <button className="btn" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button>
          </div>
        </>
      )}
    </>
  );
}
