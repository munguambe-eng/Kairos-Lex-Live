"""
The Kairos Lex reporting engine (demo).

Implements GIFIM threshold reporting the way a reporting entity runs it:

* Single transactions at or above the source threshold are reported per day.
* Structured (split) activity: transactions BELOW the single threshold are summed per
  account; at least two transactions whose total reaches the threshold are flagged.
  The cascade runs daily, then weekly (Mon-Fri), then monthly; a transaction flagged
  by a shorter window never counts again.
* A flagged transaction with a missing mandatory fact is held, listed with what is
  missing, and goes out in a follow-up report once the data is completed.
* Nothing is reported twice.
"""
from __future__ import annotations

import hashlib
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta

from .synthetic import AS_OF, BANK, Dataset, Txn

SOURCES = {
    "CTR": {
        "label": "Cash transactions",
        "short": "Cash (CTR)",
        "single_threshold": 250_000,
        "structured_threshold": 250_000,
        "codes": {"SINGLE": "CTR", "DAILY": "DCTR", "WEEKLY": "WCTR", "MONTHLY": "MCTR"},
        "what": "Teller and ATM cash deposits and withdrawals",
    },
    "EFT": {
        "label": "National electronic transfers",
        "short": "Electronic (EFT)",
        "single_threshold": 750_000,
        "structured_threshold": 750_000,
        "codes": {"SINGLE": "EFT", "DAILY": "DEFT", "WEEKLY": "WEFT", "MONTHLY": "MEFT"},
        "what": "Interbank, internet, mobile, wallet and card transactions",
    },
    "IFT": {
        "label": "International funds transfers",
        "short": "International (IFT)",
        "single_threshold": 750_000,
        "structured_threshold": 750_000,
        "codes": {"SINGLE": "IFT", "DAILY": "DIFT", "WEEKLY": "WIFT", "MONTHLY": "MIFT"},
        "what": "Inward and outward SWIFT transfers",
    },
}
FREQUENCIES = ["SINGLE", "DAILY", "WEEKLY", "MONTHLY"]
MIN_STRUCTURED_TXNS = 2


def _h(s: str) -> float:
    """Deterministic pseudo-random number in [0, 1) from a string."""
    return int(hashlib.sha1(s.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def next_business_day(d: date) -> date:
    d += timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def add_business_days(d: date, n: int) -> date:
    for _ in range(n):
        d = next_business_day(d)
    return d


def business_days_between(a: date, b: date) -> int:
    if b <= a:
        return 0
    n, d = 0, a
    while d < b:
        d = next_business_day(d)
        n += 1
    return n


@dataclass
class Flag:
    id: str
    source: str
    frequency: str
    period_start: date
    period_end: date
    period_label: str
    acid: str
    txns: list[Txn]

    @property
    def total(self) -> float:
        return round(sum(t.amount_mzn for t in self.txns), 2)


@dataclass
class LedgerEntry:
    txn: Txn
    flag: Flag
    status: str = "PENDING"  # REPORTED | AWAITING | HELD
    issues: list[str] = field(default_factory=list)
    report_id: str | None = None
    held_since: date | None = None
    resolved_on: date | None = None


@dataclass
class Report:
    id: str  # entity_reference
    code: str
    source: str
    frequency: str
    period_start: date
    period_end: date
    period_label: str
    seq: int
    generated_on: date
    status: str  # GENERATED | SUBMITTED | ACCEPTED | REJECTED
    status_on: date
    entries: list[LedgerEntry] = field(default_factory=list)
    reason: str | None = None
    replaces: str | None = None

    @property
    def total(self) -> float:
        return round(sum(e.txn.amount_mzn for e in self.entries), 2)

    @property
    def customers(self) -> int:
        return len({e.txn.account.customer.cif for e in self.entries})


def issues_for(t: Txn, on: date) -> list[str]:
    """Missing mandatory goAML facts for a transaction, as known on a given day."""
    out: list[str] = []
    c = t.account.customer
    customer_fixed = c.data_fixed_on is not None and c.data_fixed_on <= on
    if not customer_fixed and c.gaps:
        labels = {
            "birthdate": "Birth date missing",
            "nationality": "Nationality missing",
            "id": "ID document missing",
            "tax_number": "Tax number (NUIT) missing",
            "signatory_nationality": "Signatory nationality missing",
            "signatory_birthdate": "Signatory birth date missing",
        }
        out.extend(labels[g] for g in sorted(c.gaps))
    if t.source == "IFT":
        # Counterparty facts come from the payment message; operations completes them
        fix_days = 2 + int(_h(t.id + "fix") * 14)
        fixed = _h(t.id + "fixed") < 0.8 and add_business_days(t.day, fix_days) <= on
        if not fixed:
            if t.direction == "OUT" and not t.counterparty_bic:
                out.append("Beneficiary bank BIC missing")
            if t.direction == "IN" and not t.counterparty_country:
                out.append("Remitter country missing")
    return out


def resolution_date(t: Txn, start: date) -> date | None:
    """First business day from `start` on which the transaction is complete, if any."""
    d = start
    while d <= AS_OF:
        if not issues_for(t, d):
            return d
        d = next_business_day(d)
    return None


class Engine:
    def __init__(self, ds: Dataset) -> None:
        self.ds = ds
        self.flags: list[Flag] = []
        self.ledger: dict[str, LedgerEntry] = {}
        self.reports: dict[str, Report] = {}
        self._run()

    # ------------------------------------------------------------------ detection
    def _run(self) -> None:
        by_source_day: dict[tuple[str, date], list[Txn]] = defaultdict(list)
        for t in self.ds.txns:
            by_source_day[(t.source, t.day)].append(t)

        flagged: set[str] = set()
        fseq = 0

        def make_flag(source: str, freq: str, start: date, end: date, label: str, acid: str, txns: list[Txn]) -> None:
            nonlocal fseq
            fseq += 1
            f = Flag(f"F{fseq:05d}", source, freq, start, end, label, acid, txns)
            self.flags.append(f)
            for t in txns:
                flagged.add(t.id)

        days = self.ds.days
        for source, cfg in SOURCES.items():
            single_t, struct_t = cfg["single_threshold"], cfg["structured_threshold"]
            # SINGLE + DAILY, per business day
            for d in days:
                if next_business_day(d) > AS_OF:
                    continue  # not processed yet
                txns = by_source_day.get((source, d), [])
                singles = [t for t in txns if t.amount_mzn >= single_t]
                for t in singles:
                    make_flag(source, "SINGLE", d, d, d.isoformat(), t.account.acid, [t])
                below: dict[str, list[Txn]] = defaultdict(list)
                for t in txns:
                    if t.amount_mzn < single_t:
                        below[t.account.acid].append(t)
                for acid, ts in below.items():
                    if len(ts) >= MIN_STRUCTURED_TXNS and sum(x.amount_mzn for x in ts) >= struct_t:
                        make_flag(source, "DAILY", d, d, d.isoformat(), acid, ts)
            # WEEKLY (Mon-Fri), on what the daily window did not flag
            weeks: dict[tuple[int, int], list[date]] = defaultdict(list)
            for d in days:
                iso = d.isocalendar()
                weeks[(iso[0], iso[1])].append(d)
            for (y, w), wd in sorted(weeks.items()):
                mon = wd[0] - timedelta(days=wd[0].weekday())
                fri = mon + timedelta(days=4)
                if next_business_day(fri) > AS_OF:
                    continue
                below = defaultdict(list)
                for d in wd:
                    for t in by_source_day.get((source, d), []):
                        if t.amount_mzn < single_t and t.id not in flagged:
                            below[t.account.acid].append(t)
                for acid, ts in below.items():
                    if len(ts) >= MIN_STRUCTURED_TXNS and sum(x.amount_mzn for x in ts) >= struct_t:
                        make_flag(source, "WEEKLY", mon, fri, f"{y}W{w:02d}", acid, ts)
            # MONTHLY, on what daily and weekly did not flag
            months: dict[tuple[int, int], list[date]] = defaultdict(list)
            for d in days:
                months[(d.year, d.month)].append(d)
            for (y, m), md in sorted(months.items()):
                last = md[-1]
                first_next = date(y + (m == 12), m % 12 + 1, 1)
                if (first_next - timedelta(days=1)) > last or next_business_day(last) > AS_OF:
                    continue  # month not complete in the window
                below = defaultdict(list)
                for d in md:
                    for t in by_source_day.get((source, d), []):
                        if t.amount_mzn < single_t and t.id not in flagged:
                            below[t.account.acid].append(t)
                for acid, ts in below.items():
                    if len(ts) >= MIN_STRUCTURED_TXNS and sum(x.amount_mzn for x in ts) >= struct_t:
                        make_flag(source, "MONTHLY", md[0], last, f"{y}{m:02d}", acid, ts)

        self._build_reports()

    # -------------------------------------------------------------------- reports
    def _ref(self, source: str, freq: str, label: str, seq: int) -> str:
        code = SOURCES[source]["codes"][freq]
        lab = label.replace("-", "")
        return f"KAIROS.{code}.{lab}-{seq:02d}"

    def _status(self, ref: str, generated: date) -> tuple[str, date, str | None]:
        age = business_days_between(generated, AS_OF)
        if age <= 1:
            return "GENERATED", generated, None
        submitted = add_business_days(generated, 1)
        if age <= 5:
            return "SUBMITTED", submitted, None
        decided = add_business_days(submitted, 3)
        if _h(ref + "rej") < 0.045:
            reason = [
                "Rejected by the FIU: duplicate entity reference",
                "Rejected by the FIU: reporting person not registered",
                "Rejected by the FIU: file received outside the submission window",
            ][int(_h(ref) * 3)]
            return "REJECTED", decided, reason
        return "ACCEPTED", decided, None

    def _build_reports(self) -> None:
        # Group flags per (source, frequency, period)
        groups: dict[tuple[str, str, str], list[Flag]] = defaultdict(list)
        for f in self.flags:
            groups[(f.source, f.frequency, f.period_label)].append(f)

        followups: dict[tuple[str, str, str, date], list[LedgerEntry]] = defaultdict(list)
        group_meta: dict[tuple[str, str, str], tuple[date, date]] = {}

        for key, flags in groups.items():
            source, freq, label = key
            pstart, pend = flags[0].period_start, flags[0].period_end
            group_meta[key] = (pstart, pend)
            cycle = next_business_day(pend)
            complete: list[LedgerEntry] = []
            for f in flags:
                for t in f.txns:
                    e = LedgerEntry(txn=t, flag=f)
                    self.ledger[t.id] = e
                    iss = issues_for(t, cycle)
                    if iss:
                        e.status, e.issues, e.held_since = "HELD", iss, cycle
                        res = resolution_date(t, next_business_day(cycle))
                        if res is not None:
                            e.resolved_on = res
                            followups[(source, freq, label, res)].append(e)
                    else:
                        complete.append(e)
            if complete:
                self._emit(source, freq, label, pstart, pend, cycle, complete)

        # Follow-up reports (-02, -03 ...) for transactions completed later
        for (source, freq, label, res), entries in sorted(followups.items(), key=lambda kv: kv[0][3]):
            pstart, pend = group_meta[(source, freq, label)]
            gen = res if res.weekday() < 5 else next_business_day(res)
            if gen > AS_OF:
                continue
            for e in entries:
                e.issues_resolved = list(e.issues)  # type: ignore[attr-defined]
            self._emit(source, freq, label, pstart, pend, gen, entries)

    def _emit(self, source: str, freq: str, label: str, pstart: date, pend: date, gen: date, entries: list[LedgerEntry]) -> None:
        seq = 1 + sum(1 for r in self.reports.values() if r.source == source and r.frequency == freq and r.period_label == label)
        ref = self._ref(source, freq, label, seq)
        status, status_on, reason = self._status(ref, gen)
        rep = Report(ref, SOURCES[source]["codes"][freq], source, freq, pstart, pend, label, seq, gen, status, status_on, list(entries), reason)
        self.reports[ref] = rep
        if status == "REJECTED":
            # Corrected and resubmitted two business days later
            regen = add_business_days(status_on, 2)
            if regen <= AS_OF:
                seq2 = seq + 1
                ref2 = self._ref(source, freq, label, seq2)
                st2, st2_on, _ = self._status(ref2 + "ok", regen)
                if st2 == "REJECTED":
                    st2 = "ACCEPTED"
                rep2 = Report(ref2, rep.code, source, freq, pstart, pend, label, seq2, regen, st2, st2_on, list(entries), None, replaces=ref)
                self.reports[ref2] = rep2
                final = rep2
            else:
                final = rep
        else:
            final = rep
        for e in entries:
            e.report_id = final.id
            e.status = "AWAITING" if final.status == "GENERATED" else ("REJECTED" if final.status == "REJECTED" else "REPORTED")


def build() -> Engine:
    return Engine(Dataset())


if __name__ == "__main__":  # quick profile
    import time

    t0 = time.time()
    eng = build()
    print(f"built in {time.time() - t0:.1f}s")
    print("txns", len(eng.ds.txns), "flags", len(eng.flags), "ledger", len(eng.ledger), "reports", len(eng.reports))
    from collections import Counter

    print(Counter(f.source + ":" + f.frequency for f in eng.flags))
    print(Counter(e.status for e in eng.ledger.values()))
    print(Counter(r.status for r in eng.reports.values()))
    print(Counter(i for e in eng.ledger.values() if e.status == "HELD" for i in e.issues))
    print("bank", BANK["name"])
