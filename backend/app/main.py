"""Kairos Lex demo API + static dashboard."""
from __future__ import annotations

import os
from collections import Counter, defaultdict
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from .engine import FREQUENCIES, SOURCES, Engine, LedgerEntry, Report, build, business_days_between, next_business_day
from .synthetic import AS_OF, BANK, BRANCHES, START
from . import excel
from .xmlgen import build_xml, validate

app = FastAPI(title="Kairos Lex", version="1.0.0", docs_url="/api/docs", openapi_url="/api/openapi.json")
ENGINE: Engine = build()
BRANCH_NAME = {b[0]: b[1] for b in BRANCHES}
SRC = list(SOURCES)
STATUS_LABEL = {
    "GENERATED": "Ready to submit",
    "SUBMITTED": "With the FIU",
    "ACCEPTED": "Accepted",
    "REJECTED": "Rejected",
}


# ------------------------------------------------------------------ helpers
def window(period: str) -> tuple[date, date]:
    if period == "30d":
        return AS_OF - timedelta(days=30), AS_OF
    if period == "90d":
        return AS_OF - timedelta(days=90), AS_OF
    return START, AS_OF


def sources(source: str) -> list[str]:
    return SRC if source in ("", "ALL", None) else [source]


def entries(period: str, source: str) -> list[LedgerEntry]:
    a, b = window(period)
    ss = sources(source)
    return [e for e in ENGINE.ledger.values() if a <= e.txn.day <= b and e.txn.source in ss]


def reports(period: str, source: str) -> list[Report]:
    a, b = window(period)
    ss = sources(source)
    return [r for r in ENGINE.reports.values() if a <= r.generated_on <= b and r.source in ss]


def days_held(e: LedgerEntry) -> int:
    if e.held_since is None:
        return 0
    end = e.resolved_on if e.resolved_on and e.status != "HELD" else AS_OF
    return business_days_between(e.held_since, end)


def report_row(r: Report) -> dict:
    return {
        "id": r.id,
        "code": r.code,
        "source": r.source,
        "frequency": r.frequency,
        "period": r.period_label,
        "period_start": r.period_start.isoformat(),
        "period_end": r.period_end.isoformat(),
        "seq": r.seq,
        "generated_on": r.generated_on.isoformat(),
        "status": r.status,
        "status_label": STATUS_LABEL[r.status],
        "status_on": r.status_on.isoformat(),
        "txns": len(r.entries),
        "customers": r.customers,
        "total_mzn": r.total,
        "reason": r.reason,
        "replaces": r.replaces,
        "follow_up": r.seq > 1 and not r.replaces,
    }


@lru_cache(maxsize=2048)
def xml_for(ref: str) -> tuple[bytes, tuple[str, ...]]:
    rep = ENGINE.reports[ref]
    x = build_xml(rep)
    return x, tuple(validate(x))


# ---------------------------------------------------------------------- API
@app.get("/api/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/meta")
def meta() -> dict:
    last_cycle = AS_OF
    return {
        "bank": BANK,
        "as_of": AS_OF.isoformat(),
        "window_start": START.isoformat(),
        "last_cycle": last_cycle.isoformat(),
        "next_cycle": next_business_day(AS_OF).isoformat(),
        "sources": {k: {kk: vv for kk, vv in v.items()} for k, v in SOURCES.items()},
        "frequencies": FREQUENCIES,
        "demo": True,
    }


@app.get("/api/overview")
def overview(period: str = "90d", source: str = "ALL") -> dict:
    a, b = window(period)
    ss = sources(source)
    es = entries(period, source)
    rs = reports(period, source)
    evaluated = [t for t in ENGINE.ds.txns if a <= t.day <= b and t.source in ss]
    processed = [t for t in evaluated if next_business_day(t.day) <= AS_OF]

    st = Counter(e.status for e in es)
    final_report = {e.txn.id: ENGINE.reports[e.report_id] for e in es if e.report_id}
    in_report = [e for e in es if e.status in ("REPORTED", "AWAITING", "REJECTED")]
    accepted = sum(1 for e in in_report if final_report[e.txn.id].status == "ACCEPTED")
    with_fiu = sum(1 for e in in_report if final_report[e.txn.id].status == "SUBMITTED")
    ready = sum(1 for e in in_report if final_report[e.txn.id].status == "GENERATED")
    rejected = sum(1 for e in in_report if final_report[e.txn.id].status == "REJECTED")

    flow = {
        "evaluated": len(processed),
        "not_reportable": len(processed) - len(es),
        "flagged": len(es),
        "in_report": len(in_report),
        "held": st.get("HELD", 0),
        "accepted": accepted,
        "with_fiu": with_fiu,
        "ready": ready,
        "rejected": rejected,
        "flagged_amount": round(sum(e.txn.amount_mzn for e in es), 2),
        "evaluated_amount": round(sum(t.amount_mzn for t in processed), 2),
    }

    flow_by = {}
    for s_ in ss:
        se = [e for e in es if e.txn.source == s_]
        sin = [e for e in se if e.status in ("REPORTED", "AWAITING", "REJECTED")]
        flow_by[s_] = {
            "flagged": len(se),
            "in_report": len(sin),
            "held": sum(1 for e in se if e.status == "HELD"),
            "accepted": sum(1 for e in sin if final_report[e.txn.id].status == "ACCEPTED"),
            "with_fiu": sum(1 for e in sin if final_report[e.txn.id].status == "SUBMITTED"),
            "ready": sum(1 for e in sin if final_report[e.txn.id].status == "GENERATED"),
        }

    # Weekly series of flagged amount and count by source
    weeks: dict[date, dict[str, list[float]]] = defaultdict(lambda: {s: [0.0, 0] for s in SRC})
    d = a - timedelta(days=a.weekday())
    while d <= b:
        weeks[d]  # materialise empty weeks
        d += timedelta(days=7)
    for e in es:
        wk = e.txn.day - timedelta(days=e.txn.day.weekday())
        weeks[wk][e.txn.source][0] += e.txn.amount_mzn
        weeks[wk][e.txn.source][1] += 1
    series = [
        {"week": wk.isoformat(), **{s: round(v[s][0], 2) for s in SRC}, **{f"{s}_n": v[s][1] for s in SRC}}
        for wk, v in sorted(weeks.items())
    ]

    by_freq = {s: Counter() for s in SRC}
    for e in es:
        by_freq[e.txn.source][e.flag.frequency] += 1

    rstatus = Counter(r.status for r in rs)
    return {
        "kpis": {
            "flagged_txns": len(es),
            "flagged_amount": flow["flagged_amount"],
            "customers_flagged": len({e.txn.account.customer.cif for e in es}),
            "accounts_flagged": len({e.txn.account.acid for e in es}),
            "reports": len(rs),
            "reports_accepted": rstatus.get("ACCEPTED", 0),
            "reports_with_fiu": rstatus.get("SUBMITTED", 0),
            "reports_ready": rstatus.get("GENERATED", 0),
            "reports_rejected": rstatus.get("REJECTED", 0),
            "follow_ups": sum(1 for r in rs if r.seq > 1),
            "held_txns": st.get("HELD", 0),
            "held_amount": round(sum(e.txn.amount_mzn for e in es if e.status == "HELD"), 2),
            "pct_reported": round(len(in_report) / len(es), 4) if es else 1,
            "xsd_valid": sum(1 for r in rs if not xml_for(r.id)[1]),
        },
        "flow": flow,
        "flow_by_source": flow_by,
        "series": series,
        "by_frequency": {s: {f: by_freq[s].get(f, 0) for f in FREQUENCIES} for s in ss},
        "recent_reports": [report_row(r) for r in sorted(rs, key=lambda r: (r.generated_on, r.id), reverse=True)[:7]],
    }


@app.get("/api/reports")
def list_reports(
    period: str = "90d",
    source: str = "ALL",
    status: str = "ALL",
    frequency: str = "ALL",
    q: str = "",
    page: int = Query(1, ge=1),
    size: int = Query(25, ge=5, le=100),
) -> dict:
    rs = reports(period, source)
    counts = Counter(r.status for r in rs)
    if status != "ALL":
        rs = [r for r in rs if r.status == status]
    if frequency != "ALL":
        rs = [r for r in rs if r.frequency == frequency]
    if q:
        ql = q.lower()
        rs = [r for r in rs if ql in r.id.lower() or any(ql in e.txn.account.customer.name.lower() for e in r.entries)]
    rs.sort(key=lambda r: (r.generated_on, r.id), reverse=True)
    total = len(rs)
    page_rows = rs[(page - 1) * size: page * size]
    return {"total": total, "page": page, "size": size, "status_counts": dict(counts), "rows": [report_row(r) for r in page_rows]}


@app.get("/api/reports/{ref}")
def report_detail(ref: str) -> dict:
    r = ENGINE.reports.get(ref)
    if not r:
        raise HTTPException(404, "Report not found")
    x, errs = xml_for(ref)
    txt = x.decode()
    lines = txt.splitlines()
    txns = []
    for e in sorted(r.entries, key=lambda e: (e.txn.day, e.txn.id)):
        t = e.txn
        txns.append({
            "id": t.id,
            "day": t.day.isoformat(),
            "customer": t.account.customer.name,
            "cif": t.account.customer.cif,
            "acid": t.account.acid,
            "account": t.account.number,
            "channel": t.channel,
            "direction": t.direction,
            "amount_mzn": t.amount_mzn,
            "counterparty": t.counterparty_name if t.source != "CTR" else None,
            "country": t.counterparty_country,
            "was_held": e.held_since is not None,
        })
    replaced_by = next((o.id for o in ENGINE.reports.values() if o.replaces == ref), None)
    return {
        **report_row(r),
        "source_label": SOURCES[r.source]["label"],
        "threshold": SOURCES[r.source]["single_threshold" if r.frequency == "SINGLE" else "structured_threshold"],
        "replaced_by": replaced_by,
        "xml": {"valid": not errs, "errors": list(errs), "bytes": len(x), "lines": len(lines), "preview": "\n".join(lines[:140])},
        "transactions": txns,
    }


@app.get("/api/reports/{ref}/xml")
def report_xml(ref: str) -> Response:
    if ref not in ENGINE.reports:
        raise HTTPException(404, "Report not found")
    x, _ = xml_for(ref)
    return Response(x, media_type="application/xml", headers={"Content-Disposition": f'attachment; filename="{ref}.xml"'})


@app.get("/api/held")
def held(period: str = "all", source: str = "ALL") -> dict:
    es = entries(period, source)
    held_now = [e for e in es if e.status == "HELD"]
    resolved = [e for e in es if e.held_since is not None and e.status != "HELD"]

    groups: dict[str, dict] = {}
    for e in held_now:
        for i in e.issues:
            g = groups.setdefault(i, {"issue": i, "txns": 0, "amount": 0.0, "accounts": set(), "customers": set()})
            g["txns"] += 1
            g["amount"] += e.txn.amount_mzn
            g["accounts"].add(e.txn.account.acid)
            g["customers"].add(e.txn.account.customer.cif)
    issue_rows = sorted(
        ({**g, "amount": round(g["amount"], 2), "accounts": len(g["accounts"]), "customers": len(g["customers"])} for g in groups.values()),
        key=lambda g: g["txns"], reverse=True,
    )

    buckets = [("1–5 days", 0, 5), ("6–10 days", 6, 10), ("11–20 days", 11, 20), ("21–40 days", 21, 40), ("Over 40 days", 41, 10_000)]
    aging = []
    for label, lo, hi in buckets:
        sel = [e for e in held_now if lo <= days_held(e) <= hi]
        aging.append({"bucket": label, "txns": len(sel), "amount": round(sum(e.txn.amount_mzn for e in sel), 2)})

    # Customers to fix: one row per customer with everything that blocks them
    by_cust: dict[str, dict] = {}
    for e in held_now:
        c = e.txn.account.customer
        row = by_cust.setdefault(c.cif, {
            "cif": c.cif, "customer": c.name, "kind": c.kind, "branch": BRANCH_NAME[c.branch],
            "issues": set(), "txns": 0, "amount": 0.0, "oldest_days": 0, "sources": set(),
        })
        row["issues"].update(e.issues)
        row["txns"] += 1
        row["amount"] += e.txn.amount_mzn
        row["oldest_days"] = max(row["oldest_days"], days_held(e))
        row["sources"].add(e.txn.source)
    to_fix = sorted(
        ({**r, "issues": sorted(r["issues"]), "sources": sorted(r["sources"]), "amount": round(r["amount"], 2)} for r in by_cust.values()),
        key=lambda r: (-r["oldest_days"], -r["amount"]),
    )

    branch = Counter()
    for e in held_now:
        branch[BRANCH_NAME[e.txn.account.branch]] += 1

    avg_resolve = round(sum(days_held(e) for e in resolved) / len(resolved), 1) if resolved else 0
    return {
        "kpis": {
            "held_txns": len(held_now),
            "held_amount": round(sum(e.txn.amount_mzn for e in held_now), 2),
            "customers_to_fix": len(by_cust),
            "oldest_days": max((days_held(e) for e in held_now), default=0),
            "avg_days_held": round(sum(days_held(e) for e in held_now) / len(held_now), 1) if held_now else 0,
            "resolved_txns": len(resolved),
            "avg_days_to_resolve": avg_resolve,
        },
        "issues": issue_rows,
        "aging": aging,
        "by_branch": [{"branch": k, "txns": v} for k, v in branch.most_common()],
        "customers": to_fix[:60],
    }


@app.get("/api/risk")
def risk(period: str = "90d", source: str = "ALL") -> dict:
    es = entries(period, source)
    structured = [e for e in es if e.flag.frequency != "SINGLE"]

    # Where structured amounts sit relative to the threshold (share of threshold, 5% bins)
    bins = Counter()
    for e in structured:
        thr = SOURCES[e.txn.source]["single_threshold"]
        share = min(e.txn.amount_mzn / thr, 0.9999)
        bins[int(share * 20)] += 1
    near = [{"from": i * 5, "to": i * 5 + 5, "txns": bins.get(i, 0)} for i in range(20)]

    # Accounts flagged repeatedly
    acc_flags: dict[str, set] = defaultdict(set)
    acc_amt: dict[str, float] = defaultdict(float)
    for e in es:
        acc_flags[e.txn.account.acid].add(e.flag.id)
        acc_amt[e.txn.account.acid] += e.txn.amount_mzn
    accounts = {a.acid: a for a in ENGINE.ds.accounts}
    top = sorted(acc_flags, key=lambda k: (len(acc_flags[k]), acc_amt[k]), reverse=True)[:12]
    top_rows = [{
        "acid": k,
        "account": accounts[k].number,
        "customer": accounts[k].customer.name,
        "kind": accounts[k].customer.kind,
        "branch": BRANCH_NAME[accounts[k].branch],
        "flags": len(acc_flags[k]),
        "amount": round(acc_amt[k], 2),
        "sources": sorted({e.txn.source for e in es if e.txn.account.acid == k}),
    } for k in top]

    channel = defaultdict(lambda: {"txns": 0, "amount": 0.0})
    for e in es:
        channel[e.txn.channel]["txns"] += 1
        channel[e.txn.channel]["amount"] += e.txn.amount_mzn
    channels = sorted(({"channel": k, "txns": v["txns"], "amount": round(v["amount"], 2)} for k, v in channel.items()), key=lambda r: -r["amount"])

    # Calendar: flagged transactions per business day
    cal = Counter(e.txn.day for e in es)
    a, b = window(period)
    days = []
    d = a
    while d <= b:
        if d.weekday() < 5:
            days.append({"day": d.isoformat(), "txns": cal.get(d, 0)})
        d += timedelta(days=1)

    dep = sum(e.txn.amount_mzn for e in es if e.txn.direction == "IN")
    wd = sum(e.txn.amount_mzn for e in es if e.txn.direction == "OUT")
    repeat = sum(1 for k in acc_flags if len(acc_flags[k]) >= 2)

    by_branch = Counter()
    for e in es:
        by_branch[BRANCH_NAME[e.txn.account.branch]] += e.txn.amount_mzn

    countries = Counter(e.txn.counterparty_country for e in es if e.txn.source == "IFT" and e.txn.counterparty_country)

    return {
        "kpis": {
            "flags": len({e.flag.id for e in es}),
            "repeat_accounts": repeat,
            "structured_share": round(len(structured) / len(es), 4) if es else 0,
            "avg_txns_per_flag": round(len(structured) / max(1, len({e.flag.id for e in structured})), 1),
            "deposits": round(dep, 2),
            "withdrawals": round(wd, 2),
            "abroad_txns": sum(1 for e in es if e.txn.location == "Abroad"),
        },
        "near_threshold": near,
        "top_accounts": top_rows,
        "channels": channels,
        "calendar": days,
        "by_branch": [{"branch": k, "amount": round(v, 2)} for k, v in by_branch.most_common()],
        "countries": [{"country": k, "txns": v} for k, v in countries.most_common(8)],
    }


@app.get("/api/accounts/{acid}")
def account_detail(acid: str, period: str = "all") -> dict:
    acc = next((a for a in ENGINE.ds.accounts if a.acid == acid), None)
    if not acc:
        raise HTTPException(404, "Account not found")
    a, b = window(period)
    es = [e for e in ENGINE.ledger.values() if e.txn.account.acid == acid and a <= e.txn.day <= b]
    flags: dict[str, dict] = {}
    for e in es:
        f = e.flag
        row = flags.setdefault(f.id, {
            "id": f.id, "source": f.source, "frequency": f.frequency, "period": f.period_label,
            "start": f.period_start.isoformat(), "end": f.period_end.isoformat(),
            "threshold": SOURCES[f.source]["single_threshold" if f.frequency == "SINGLE" else "structured_threshold"],
            "total": f.total, "report_id": e.report_id, "status": e.status, "txns": [],
        })
    for f in flags.values():
        src_flag = next(fl for fl in ENGINE.flags if fl.id == f["id"])
        f["txns"] = [{"id": t.id, "day": t.day.isoformat(), "amount_mzn": t.amount_mzn, "direction": t.direction, "channel": t.channel}
                     for t in sorted(src_flag.txns, key=lambda t: (t.day, t.id))]
    c = acc.customer
    return {
        "acid": acc.acid,
        "account": acc.number,
        "currency": acc.currency,
        "branch": BRANCH_NAME[acc.branch],
        "customer": {"cif": c.cif, "name": c.name, "kind": c.kind, "sector": c.sector},
        "flags": sorted(flags.values(), key=lambda f: f["start"], reverse=True),
    }


# ----------------------------------------------------------------------------- Excel

MAX_UPLOAD = 5 * 1024 * 1024
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@app.get("/api/excel/spec")
def excel_spec() -> dict:
    return excel.spec()


@app.get("/api/excel/template")
def excel_template(sample: bool = False) -> Response:
    name = "Kairos-Lex-sample-DCTR.xlsx" if sample else "Kairos-Lex-goAML-template.xlsx"
    return Response(excel.build_template(sample), media_type=XLSX, headers={"Content-Disposition": f'attachment; filename="{name}"'})


async def _read_upload(file: UploadFile) -> excel.Result:
    data = await file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "The file is larger than 5 MB. Split the transactions over several workbooks.")
    if not (file.filename or "").lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(400, "Upload an Excel workbook (.xlsx).")
    return excel.read(data)


@app.post("/api/excel/check")
async def excel_check(file: UploadFile = File(...)) -> dict:
    res = await _read_upload(file)
    xml_lines = res.xml.decode("utf-8").splitlines() if res.xml else []
    return {
        "file": file.filename,
        "ready": bool(res.xml) and not res.errors and not res.xml_errors,
        "errors": [i.as_dict() for i in res.errors][:300],
        "warnings": [i.as_dict() for i in res.warnings][:300],
        "error_count": len(res.errors),
        "warning_count": len(res.warnings),
        "summary": res.summary,
        "transactions": res.preview,
        "xml_valid": bool(res.xml) and not res.xml_errors,
        "xml_errors": res.xml_errors,
        "xml_preview": "\n".join(xml_lines[:160]),
        "xml_lines": len(xml_lines),
        "filename": res.filename,
    }


@app.post("/api/excel/xml")
async def excel_xml(file: UploadFile = File(...)) -> Response:
    res = await _read_upload(file)
    if res.errors or not res.xml or res.xml_errors:
        raise HTTPException(422, "The workbook still has problems. Check it again and fix the errors first.")
    return Response(res.xml, media_type="application/xml", headers={"Content-Disposition": f'attachment; filename="{res.filename}"'})


@app.get("/api/rules")
def rules() -> dict:
    return {
        "sources": [
            {"key": k, "label": v["label"], "what": v["what"], "single": v["single_threshold"], "structured": v["structured_threshold"], "codes": v["codes"]}
            for k, v in SOURCES.items()
        ],
    }


# -------------------------------------------------------------- static SPA
DIST = Path(os.environ.get("KAIROS_LEX_STATIC", Path(__file__).resolve().parents[2] / "frontend" / "dist"))
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = DIST / path
        if path and f.is_file():
            return FileResponse(f)
        return FileResponse(DIST / "index.html")
else:
    @app.get("/", include_in_schema=False)
    def root() -> JSONResponse:
        return JSONResponse({"service": "Kairos Lex API", "docs": "/api/docs"})
