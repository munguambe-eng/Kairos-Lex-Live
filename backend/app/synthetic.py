"""
Synthetic data for the Kairos Lex demo.

Every customer, account and transaction here is invented. The bank is the
fictional Kairos Bank Mozambique S.A. Names are drawn from generic name lists
and combined at random; any resemblance to a real person or company is
coincidental. The generator is seeded, so the demo is identical on every start.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from datetime import date, timedelta

SEED = 20261218

BANK = {
    "name": "Kairos Bank Mozambique S.A.",
    "short": "Kairos Bank",
    "swift": "KAIRSMZM",
    "rentity_id": 9999,
    "country": "MZ",
    "currency": "MZN",
}

# Demo window: the second half of 2026, up to a Friday "today".
START = date(2026, 7, 1)
AS_OF = date(2026, 12, 18)

BRANCHES = [
    ("001", "Maputo Sede", "Maputo"),
    ("002", "Polana", "Maputo"),
    ("003", "Matola", "Matola"),
    ("004", "Beira", "Beira"),
    ("005", "Nampula", "Nampula"),
    ("006", "Quelimane", "Quelimane"),
    ("007", "Tete", "Tete"),
    ("008", "Pemba", "Pemba"),
]

FIRST_NAMES = [
    "Amélia", "Ana", "Arlindo", "Benedita", "Carlos", "Celeste", "Dércio", "Edson", "Elisa",
    "Fátima", "Fernando", "Graça", "Helena", "Hélio", "Inês", "Isabel", "Jacinto", "Joana",
    "Jorge", "Júlio", "Lurdes", "Manuel", "Marta", "Mateus", "Nelson", "Olga", "Paulo",
    "Rosa", "Rui", "Sérgio", "Sónia", "Teresa", "Tomás", "Valdemar", "Vânia", "Zacarias",
    "Abel", "Cândida", "Domingos", "Ernesto", "Filomena", "Gervásio", "Lídia", "Orlando",
]
LAST_NAMES = [
    "Bila", "Chissano", "Cossa", "Cumbe", "Fumo", "Guambe", "Langa", "Macamo", "Machava",
    "Mabunda", "Magaia", "Maússe", "Mondlane", "Muianga", "Nhantumbo", "Nhaca", "Novela",
    "Sitoe", "Tembe", "Uamusse", "Ubisse", "Zandamela", "Mucavele", "Matsinhe", "Chilaule",
    "Massingue", "Chirindza", "Sambo", "Mussa", "Amade", "Saide", "Carimo",
]
COMPANY_A = [
    "Atlântico", "Baobá", "Índico", "Limpopo", "Zambeze", "Savana", "Marrabenta", "Xai",
    "Rovuma", "Púnguè", "Lúrio", "Inhaca", "Tofo", "Gorongosa", "Niassa", "Licuati",
    "Caju", "Coral", "Mopane", "Umbeluzi", "Incomati", "Chimoio", "Montepuez", "Changalane",
]
COMPANY_B = [
    "Logística", "Construções", "Comercial", "Agro", "Pescas", "Transportes", "Serviços",
    "Importações", "Minerais", "Energia", "Distribuição", "Imobiliária", "Têxteis",
    "Telecom", "Farmácia", "Hotelaria", "Combustíveis", "Madeiras",
]
COMPANY_SUFFIX = ["Lda", "Lda", "Lda", "SA", "E.I."]
SECTORS = [
    "Wholesale trade", "Construction", "Agriculture", "Fishing", "Transport and logistics",
    "Mining support", "Retail", "Hospitality", "Real estate", "Fuel distribution",
]
CITIES = ["Maputo", "Matola", "Beira", "Nampula", "Quelimane", "Tete", "Pemba", "Xai-Xai", "Inhambane", "Chimoio"]

COUNTERPARTY_BANKS = [
    # Fictional institutions for the other side of transfers
    ("Banco Índico Comercial", "BINDMZMA", "MZ"),
    ("Banco Zambeze de Investimento", "BZAMMZMA", "MZ"),
    ("Savana Bank", "SAVAMZMA", "MZ"),
    ("Cape Meridian Bank", "CAPMZAJJ", "ZA"),
    ("Lisboa Atlântico Banco", "LATLPTPL", "PT"),
    ("Gulf Harbour Bank", "GHBKAEAD", "AE"),
    ("Pearl River Commercial Bank", "PRCBCNSH", "CN"),
    ("Kilimanjaro Trust Bank", "KTBKTZTZ", "TZ"),
    ("Monsoon Bank of India", "MONBINBB", "IN"),
    ("Hanseatic Handelsbank", "HANSDEFF", "DE"),
]
FOREIGN_COUNTRIES = ["ZA", "PT", "AE", "CN", "TZ", "IN", "DE", "ZW", "MW", "US"]


@dataclass
class Person:
    first_name: str
    last_name: str
    gender: str
    birthdate: date | None
    nationality: str | None
    id_number: str | None
    phone: str
    address: str
    city: str
    nuit: str = ""
    country: str = "MZ"


@dataclass
class Customer:
    cif: str
    kind: str  # "corporate" | "retail"
    name: str
    city: str
    branch: str
    sector: str | None
    tax_number: str | None  # NUIT
    incorporation_number: str | None
    person: Person | None  # retail holder
    signatories: list[Person] = field(default_factory=list)
    # Data quality: facts missing in the core system at the start of the window,
    # and the date the bank completed them (None = still missing)
    gaps: set[str] = field(default_factory=set)
    data_fixed_on: date | None = None
    # Company contact details (uploaded reports); synthetic companies use defaults
    address: str | None = None
    phone: str | None = None
    country: str = "MZ"


@dataclass
class Account:
    acid: str
    number: str
    customer: Customer
    currency: str
    branch: str
    opened: date
    balance: float
    category: str  # ACM*
    account_type: str  # ATM*
    profile: str  # normal | structurer_cash | structurer_eft | high_value


@dataclass
class Txn:
    id: str
    account: Account
    day: date
    source: str  # CTR | EFT | IFT
    channel: str  # human label
    direction: str  # IN | OUT
    amount_mzn: float
    currency: str
    amount_orig: float
    counterparty_name: str
    counterparty_bank: str | None
    counterparty_bic: str | None
    counterparty_country: str | None
    counterparty_account: str | None
    location: str  # Domestic | Abroad
    description: str
    conductor: Person | None = None  # who carried out a cash transaction, if not the holder


def business_days(start: date, end: date) -> list[date]:
    out, d = [], start
    while d <= end:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def _lognorm(rng: random.Random, median: float, sigma: float, lo: float, hi: float) -> float:
    v = median * math.exp(rng.gauss(0, sigma))
    return round(min(max(v, lo), hi), 2)


def _person(rng: random.Random, gap: dict[str, float]) -> Person:
    g = rng.choice("MF")
    fn = rng.choice(FIRST_NAMES)
    city = rng.choice(CITIES)
    by = rng.randint(1955, 2002)
    bd = date(by, rng.randint(1, 12), rng.randint(1, 28))
    return Person(
        first_name=fn,
        last_name=f"{rng.choice(LAST_NAMES)}",
        gender=g,
        birthdate=bd,
        nationality="MZ" if rng.random() < 0.92 else rng.choice(["ZA", "PT", "ZW", "MW", "TZ"]),
        id_number=f"1101{rng.randint(10_000_000, 99_999_999)}{rng.choice('ABCDEFGHJKLMNPQRSTUVWXYZ')}",
        phone=f"+258 8{rng.choice('2345467')} {rng.randint(100, 999)} {rng.randint(1000, 9999)}",
        address=f"Av. {rng.choice(['Julius Nyerere', 'Eduardo Mondlane', '24 de Julho', '25 de Setembro', 'Acordos de Lusaka', 'Samora Machel', 'Vladimir Lenine'])}, {rng.randint(10, 2400)}",
        city=city,
        nuit=f"1{rng.randint(10_000_000, 99_999_999)}",
    )


class Dataset:
    """Holds the whole synthetic bank in memory."""

    def __init__(self) -> None:
        rng = random.Random(SEED)
        self.rng = rng
        self.days = business_days(START, AS_OF)
        self.customers: list[Customer] = []
        self.accounts: list[Account] = []
        self.txns: list[Txn] = []
        self._build_customers(rng)
        self._build_transactions(rng)

    # ---------------------------------------------------------------- customers
    def _build_customers(self, rng: random.Random) -> None:
        used_names: set[str] = set()
        acc_seq = 0
        for i in range(1, 1101):
            corporate = rng.random() < 0.42
            branch = rng.choice(BRANCHES)
            # ~14% of customers have a missing mandatory fact at the start of the window
            has_gap = rng.random() < 0.14
            gap = {}
            if has_gap:
                gap = rng.choice([
                    {"birthdate": 1.0}, {"nationality": 1.0}, {"id": 1.0},
                    {"nationality": 1.0, "birthdate": 1.0},
                ])
            if corporate:
                while True:
                    nm = f"{rng.choice(COMPANY_A)} {rng.choice(COMPANY_B)}, {rng.choice(COMPANY_SUFFIX)}"
                    if nm not in used_names:
                        used_names.add(nm)
                        break
                c = Customer(
                    cif=f"C{100000 + i}",
                    kind="corporate",
                    name=nm,
                    city=branch[2],
                    branch=branch[0],
                    sector=rng.choice(SECTORS),
                    tax_number=f"4{rng.randint(10_000_000, 99_999_999)}",
                    incorporation_number=f"1009{rng.randint(10000, 99999)}",
                    person=None,
                    signatories=[_person(rng, {}) for _ in range(rng.choice([1, 1, 2]))],
                )
            else:
                p = _person(rng, gap)
                c = Customer(
                    cif=f"R{200000 + i}",
                    kind="retail",
                    name=f"{p.first_name} {p.last_name}",
                    city=p.city,
                    branch=branch[0],
                    sector=None,
                    tax_number=f"1{rng.randint(10_000_000, 99_999_999)}",
                    incorporation_number=None,
                    person=p,
                )
            if has_gap:
                if corporate:
                    c.gaps = {"tax_number"} if "id" in gap else {f"signatory_{k}" for k in gap}
                else:
                    c.gaps = set(gap)
                # 70% get fixed at some point; the rest stay open
                if rng.random() < 0.70:
                    c.data_fixed_on = START + timedelta(days=rng.randint(20, (AS_OF - START).days - 2))
            self.customers.append(c)

            n_acc = 1 if rng.random() < 0.8 else 2
            for k in range(n_acc):
                acc_seq += 1
                currency = "USD" if (corporate and k == 1 and rng.random() < 0.6) else "MZN"
                self.accounts.append(Account(
                    acid=f"A{acc_seq:06d}",
                    number=f"{branch[0]}{rng.randint(1000000, 9999999)}{rng.randint(10, 99)}",
                    customer=c,
                    currency=currency,
                    branch=branch[0],
                    opened=date(rng.randint(2012, 2025), rng.randint(1, 12), rng.randint(1, 28)),
                    balance=round(_lognorm(rng, 900_000 if corporate else 85_000, 1.1, 1_000, 60_000_000), 2),
                    category="ACM2" if corporate else "ACM1",
                    account_type="ATM2" if corporate else "ATM1",
                    profile="normal",
                ))

        # Behaviour profiles that produce reportable patterns
        mzn_accounts = [a for a in self.accounts if a.currency == "MZN"]
        rng.shuffle(mzn_accounts)
        for a in mzn_accounts[:34]:
            a.profile = "structurer_cash"
        for a in mzn_accounts[34:64]:
            a.profile = "structurer_eft"
        corp = [a for a in self.accounts if a.customer.kind == "corporate"]
        rng.shuffle(corp)
        for a in corp[:70]:
            if a.profile == "normal":
                a.profile = "high_value"
        # Heavy transactors are usually well documented: keep gaps on only a few of them
        for a in self.accounts:
            c = a.customer
            if a.profile != "normal" and c.gaps and rng.random() < 0.6:
                c.gaps = set()
                c.data_fixed_on = None

    # ------------------------------------------------------------- transactions
    def _build_transactions(self, rng: random.Random) -> None:
        seq = 0
        usd_rate = 63.9

        def add(acc: Account, day: date, source: str, channel: str, direction: str, amount: float, **kw) -> None:
            nonlocal seq
            seq += 1
            # `amount` is always expressed in MZN; USD accounts book the USD equivalent
            cur = acc.currency
            mzn = round(amount, 2)
            orig = round(amount / usd_rate, 2) if cur == "USD" else mzn
            self.txns.append(Txn(
                id=f"T{seq:07d}",
                account=acc,
                day=day,
                source=source,
                channel=channel,
                direction=direction,
                amount_mzn=mzn,
                currency=cur,
                amount_orig=orig,
                counterparty_name=kw.get("cp_name", acc.customer.name),
                counterparty_bank=kw.get("cp_bank"),
                counterparty_bic=kw.get("cp_bic"),
                counterparty_country=kw.get("cp_country", "MZ"),
                counterparty_account=kw.get("cp_account"),
                location=kw.get("location", "Domestic"),
                description=kw.get("desc", channel),
            ))

        normal = [a for a in self.accounts if a.profile == "normal"]
        cash_s = [a for a in self.accounts if a.profile == "structurer_cash"]
        eft_s = [a for a in self.accounts if a.profile == "structurer_eft"]
        high = [a for a in self.accounts if a.profile == "high_value"]
        swift_capable = [a for a in self.accounts if a.customer.kind == "corporate"]

        def cp_person() -> str:
            return f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"

        def cp_company() -> str:
            return f"{rng.choice(COMPANY_A)} {rng.choice(COMPANY_B)}, {rng.choice(COMPANY_SUFFIX)}"

        for di, day in enumerate(self.days):
            season = 1.0 + 0.18 * math.sin(di / 9.0) + (0.25 if day.day >= 25 else 0)  # month-end lift

            # Everyday activity (mostly small, never reportable on its own)
            for _ in range(int(210 * season)):
                a = rng.choice(normal)
                r = rng.random()
                if r < 0.30:
                    dep = rng.random() < 0.55
                    add(a, day, "CTR", "Branch cash", "IN" if dep else "OUT",
                        _lognorm(rng, 14_000, 0.9, 500, 240_000), desc="Cash deposit at branch" if dep else "Cash withdrawal at branch")
                elif r < 0.45:
                    abroad = rng.random() < 0.05
                    add(a, day, "CTR", "ATM cash", "OUT", _lognorm(rng, 4_000, 0.6, 500, 30_000),
                        location="Abroad" if abroad else "Domestic", cp_country=rng.choice(FOREIGN_COUNTRIES) if abroad else "MZ",
                        desc="ATM cash withdrawal")
                elif r < 0.75:
                    out = rng.random() < 0.6
                    b = rng.choice(COUNTERPARTY_BANKS[:3])
                    add(a, day, "EFT", rng.choice(["Internet banking", "Mobile banking", "Interbank transfer"]),
                        "OUT" if out else "IN", _lognorm(rng, 22_000, 1.0, 200, 600_000),
                        cp_name=cp_company() if rng.random() < 0.4 else cp_person(), cp_bank=b[0], cp_bic=b[1], cp_country="MZ",
                        cp_account=f"{rng.randint(10**10, 10**11 - 1)}", desc="National electronic transfer")
                elif r < 0.92:
                    abroad = rng.random() < 0.07
                    add(a, day, "EFT", "Card purchase", "OUT", _lognorm(rng, 2_500, 0.9, 50, 90_000),
                        location="Abroad" if abroad else "Domestic", cp_country=rng.choice(FOREIGN_COUNTRIES) if abroad else "MZ",
                        cp_name="Merchant", desc="POS / online card purchase")
                else:
                    add(a, day, "EFT", "Mobile wallet", rng.choice(["IN", "OUT"]), _lognorm(rng, 3_000, 0.8, 50, 50_000),
                        cp_name=cp_person(), desc="Wallet transfer")

            # Cash structurers: several deposits just under the 250,000 MZN line
            for a in cash_s:
                if rng.random() < 0.34:
                    for _ in range(rng.choice([1, 1, 2, 2, 3])):
                        add(a, day, "CTR", "Branch cash", "IN" if rng.random() < 0.85 else "OUT",
                            round(rng.triangular(120_000, 249_500, 242_000), -2), desc="Cash deposit at branch")

            # Electronic structurers: transfers kept under 750,000 MZN
            for a in eft_s:
                if rng.random() < 0.22:
                    for _ in range(rng.choice([1, 2, 2, 3])):
                        b = rng.choice(COUNTERPARTY_BANKS[:3])
                        add(a, day, "EFT", rng.choice(["Internet banking", "Interbank transfer"]), "OUT" if rng.random() < 0.7 else "IN",
                            round(rng.triangular(380_000, 749_000, 728_000), -3), cp_name=cp_company(), cp_bank=b[0], cp_bic=b[1],
                            cp_account=f"{rng.randint(10**10, 10**11 - 1)}", desc="National electronic transfer")

            # Occasional large cash and national transfers (single-transaction reports)
            for _ in range(rng.choice([0, 1, 1, 2, 3])):
                a = rng.choice(high)
                add(a, day, "CTR", "Branch cash", "IN" if rng.random() < 0.7 else "OUT",
                    round(rng.uniform(260_000, 2_400_000), -3), desc="Cash deposit at branch")
            for _ in range(rng.choice([1, 2, 3, 4])):
                a = rng.choice(high)
                b = rng.choice(COUNTERPARTY_BANKS[:3])
                add(a, day, "EFT", "Interbank transfer", "OUT" if rng.random() < 0.6 else "IN",
                    _lognorm(rng, 1_600_000, 0.6, 760_000, 25_000_000), cp_name=cp_company(), cp_bank=b[0], cp_bic=b[1],
                    cp_account=f"{rng.randint(10**10, 10**11 - 1)}", desc="National electronic transfer")

            # International transfers (SWIFT)
            for _ in range(rng.randint(5, 13)):
                a = rng.choice(high if rng.random() < 0.7 else swift_capable)
                out = rng.random() < 0.58
                b = rng.choice(COUNTERPARTY_BANKS[3:])
                big = rng.random() < 0.42
                amt = _lognorm(rng, 1_900_000 if big else 260_000, 0.7 if big else 0.6, 20_000, 48_000_000)
                bic = b[1]
                country = b[2]
                if out and rng.random() < 0.12:
                    bic = None  # beneficiary bank BIC missing at source
                if not out and rng.random() < 0.08:
                    country = None  # remitter country missing at source
                add(a, day, "IFT", "SWIFT", "OUT" if out else "IN", amt,
                    cp_name=cp_company(), cp_bank=b[0], cp_bic=bic, cp_country=country,
                    cp_account=f"{b[2]}{rng.randint(10**12, 10**13 - 1)}", location="Abroad",
                    desc="International transfer (outward)" if out else "International transfer (inward)")
