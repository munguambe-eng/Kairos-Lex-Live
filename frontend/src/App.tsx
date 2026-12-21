import { useCallback, useEffect, useState } from "react";
import { useApi, type Filters, type Period, type Source } from "./api";
import { weekday } from "./format";
import { FAMILY, SOURCES } from "./theme";
import { Icon, KMark, Seg } from "./components/ui";
import { Overview } from "./pages/Overview";
import { Reports } from "./pages/Reports";
import { Held } from "./pages/Held";
import { Risk } from "./pages/Risk";
import { HowItWorks } from "./pages/HowItWorks";
import { Excel } from "./pages/Excel";
import { ReportDrawer } from "./components/ReportDrawer";
import { AccountDrawer } from "./components/AccountDrawer";

export type Nav = { openReport: (id: string) => void; openAccount: (acid: string) => void; go: (p: PageKey) => void };
type PageKey = "overview" | "reports" | "held" | "risk" | "excel" | "rules";
type Meta = { bank: { name: string; swift: string }; as_of: string; next_cycle: string };

const PAGES: { key: PageKey; label: string; icon: string }[] = [
  { key: "overview", label: "Overview", icon: "overview" },
  { key: "reports", label: "Reports", icon: "reports" },
  { key: "held", label: "Held transactions", icon: "held" },
  { key: "risk", label: "Risk insights", icon: "risk" },
  { key: "excel", label: "Generate from Excel", icon: "sheet" },
  { key: "rules", label: "How it works", icon: "rules" },
];

function readHash(): PageKey {
  const h = window.location.hash.replace("#/", "") as PageKey;
  return PAGES.some((p) => p.key === h) ? h : "overview";
}

export default function App() {
  const [page, setPage] = useState<PageKey>(readHash);
  const [filters, setFilters] = useState<Filters>({ period: "90d", source: "ALL" });
  const [drawer, setDrawer] = useState<{ kind: "report" | "account"; id: string } | null>(null);
  const meta = useApi<Meta>("/api/meta").data;

  useEffect(() => {
    const on = () => setPage(readHash());
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  useEffect(() => {
    document.title = `${PAGES.find((p) => p.key === page)?.label} · Kairos Lex`;
  }, [page]);

  const go = useCallback((p: PageKey) => {
    window.location.hash = `#/${p}`;
    window.scrollTo({ top: 0 });
  }, []);
  const nav: Nav = {
    go,
    openReport: (id) => setDrawer({ kind: "report", id }),
    openAccount: (acid) => setDrawer({ kind: "account", id: acid }),
  };
  const closeDrawer = useCallback(() => setDrawer(null), []);

  const showFilters = page !== "rules" && page !== "excel";
  return (
    <div className="shell">
      <aside className="rail">
        <div className="brand">
          <KMark size={30} />
          <div className="brand-name">Kairos <span>Lex</span></div>
        </div>
        <nav className="nav" aria-label="Sections">
          {PAGES.map((p) => (
            <button key={p.key} aria-current={page === p.key ? "page" : undefined} onClick={() => go(p.key)}>
              <Icon name={p.icon} /> {p.label}
            </button>
          ))}
        </nav>
        <div className="rail-foot">
          <strong>{meta?.bank.name ?? "Kairos Bank Mozambique S.A."}</strong>
          Reporting entity, {meta?.bank.swift ?? "KAIRSMZM"}
          <div className="demo-note">Demonstration. Every customer, account and transaction is synthetic.</div>
        </div>
      </aside>

      <div className="main">
        <header className="topbar">
          {showFilters && (
            <>
              <Seg<Period>
                label="Period"
                value={filters.period}
                onChange={(period) => setFilters({ ...filters, period })}
                options={[{ value: "30d", label: "30 days" }, { value: "90d", label: "90 days" }, { value: "all", label: "Since July" }]}
              />
              <Seg<"ALL" | Source>
                label="Report family"
                value={filters.source}
                onChange={(source) => setFilters({ ...filters, source })}
                options={[
                  { value: "ALL", label: "All families" },
                  ...SOURCES.map((s) => ({ value: s, label: <><span className="swatch" style={{ background: FAMILY[s].color }} />{FAMILY[s].label}</> })),
                ]}
              />
            </>
          )}
          <div className="spacer" />
          {meta && <div className="asof">Data to <b>{weekday(meta.as_of)}</b>. Next run {new Date(meta.next_cycle + "T12:00:00").toLocaleDateString("en-GB", { weekday: "long" })} at 06:00.</div>}
        </header>

        <main className="page" id="main">
          {page === "overview" && <Overview f={filters} nav={nav} />}
          {page === "reports" && <Reports f={filters} nav={nav} />}
          {page === "held" && <Held f={filters} nav={nav} />}
          {page === "risk" && <Risk f={filters} nav={nav} />}
          {page === "excel" && <Excel />}
          {page === "rules" && <HowItWorks />}
        </main>
      </div>

      {drawer?.kind === "report" && <ReportDrawer id={drawer.id} onClose={closeDrawer} nav={nav} />}
      {drawer?.kind === "account" && <AccountDrawer acid={drawer.id} onClose={closeDrawer} nav={nav} />}
    </div>
  );
}
