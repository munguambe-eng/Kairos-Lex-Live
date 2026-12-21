"""goAML 5 XML for a report, validated against the official XSD."""
from __future__ import annotations

from datetime import date, datetime
from functools import lru_cache
from pathlib import Path

from lxml import etree

from .engine import Report, SOURCES
from .synthetic import BANK, BRANCHES, Account, Person, Txn

XSD_PATH = Path(__file__).resolve().parent.parent / "schema" / "goAML_XML_Schema_5.xsd"
BRANCH_NAME = {b[0]: b[1] for b in BRANCHES}

FUNDS_CASH = "FTM15"     # Numerário
FUNDS_ACCOUNT = "FTM19"  # Fundos na conta
TT_DEPOSIT, TT_WITHDRAWAL, TT_TRANSFER = "TTM1", "TTM2", "TTM3"
TM_ATM, TM_BRANCH, TM_ELECTRONIC = "TMM1", "TMM2", "TMM4"


@lru_cache(maxsize=1)
def schema() -> etree.XMLSchema:
    return etree.XMLSchema(etree.parse(str(XSD_PATH)))


def _dt(d: date | datetime) -> str:
    if isinstance(d, datetime):
        return d.strftime("%Y-%m-%dT%H:%M:%S")
    return f"{d.isoformat()}T00:00:00"


def _el(parent: etree._Element, tag: str, text: object | None = None) -> etree._Element:
    e = etree.SubElement(parent, tag)
    if text is not None:
        e.text = str(text)
    return e


def _address(parent: etree._Element, tag: str, street: str, city: str, country: str = "MZ") -> None:
    a = _el(parent, tag)
    _el(a, "address_type", "B")
    _el(a, "address", street)
    _el(a, "city", city)
    _el(a, "country_code", country)


def _person(parent: etree._Element, tag: str, p: Person) -> None:
    e = _el(parent, tag)
    _el(e, "gender", p.gender)
    _el(e, "first_name", p.first_name)
    _el(e, "last_name", p.last_name)
    _el(e, "birthdate", _dt(p.birthdate))  # complete by construction
    _el(e, "passport_number", p.id_number)
    _el(e, "id_number", p.id_number)
    _el(e, "nationality1", p.nationality)
    _el(e, "residence", p.country)
    phones = _el(e, "phones")
    ph = _el(phones, "phone")
    _el(ph, "tph_contact_type", "P")
    _el(ph, "tph_communication_type", "M")
    _el(ph, "tph_number", p.phone.replace(" ", ""))
    addrs = _el(e, "addresses")
    _address(addrs, "address", p.address, p.city, p.country)
    _el(e, "tax_number", p.nuit)


def _my_account(parent: etree._Element, tag: str, acc: Account, as_of: date, bank: dict) -> None:
    c = acc.customer
    a = _el(parent, tag)
    _el(a, "institution_name", bank["name"])
    _el(a, "swift", bank["swift"])
    _el(a, "institution_country", bank["country"])
    _el(a, "branch", BRANCH_NAME.get(acc.branch, acc.branch))
    _el(a, "account_category", acc.category)
    _el(a, "account", acc.number)
    _el(a, "currency_code", acc.currency)
    _el(a, "account_name", c.name)
    _el(a, "client_number", c.cif)
    if c.kind == "retail":
        _el(a, "personal_account_type", acc.account_type)
    else:
        _el(a, "account_type", acc.account_type)
        ent = _el(a, "t_entity")
        _el(ent, "name", c.name)
        _el(ent, "incorporation_number", c.incorporation_number)
        _el(ent, "business", c.sector)
        _el(ent, "entity_status", "IF")
        phones = _el(ent, "phones")
        ph = _el(phones, "phone")
        _el(ph, "tph_contact_type", "B")
        _el(ph, "tph_communication_type", "L")
        _el(ph, "tph_number", (c.phone or "+25821000000").replace(" ", ""))
        addrs = _el(ent, "addresses")
        _address(addrs, "address", c.address or "Endereço registado", c.city, c.country)
        _el(ent, "incorporation_country_code", c.country)
        _el(ent, "tax_number", c.tax_number)
    signatories = [c.person] if c.kind == "retail" else c.signatories
    for i, p in enumerate(signatories):
        s = _el(a, "signatory")
        if i == 0:
            _el(s, "is_primary", "1")
        _person(s, "t_person", p)
    _el(a, "opened", _dt(acc.opened))
    _el(a, "balance", f"{acc.balance:.2f}")
    _el(a, "date_balance", _dt(as_of))
    _el(a, "status_code", "AS1")


def _counterparty_entity(parent: etree._Element, tag: str, name: str) -> None:
    e = _el(parent, tag)
    _el(e, "name", name[:255])
    _el(e, "entity_status", "IF")


def _transaction(root: etree._Element, t: Txn, as_of: date, bank: dict) -> None:
    tr = _el(root, "transaction")
    _el(tr, "transactionnumber", t.id)
    _el(tr, "internal_ref_number", f"{t.account.acid}-{t.id}")
    _el(tr, "transaction_location", BRANCH_NAME.get(t.account.branch, t.account.branch))
    _el(tr, "transaction_description", t.description)
    _el(tr, "date_transaction", _dt(t.day))
    _el(tr, "late_deposit", "false")
    _el(tr, "value_date", _dt(t.day))

    if t.source == "CTR":
        tt = TT_DEPOSIT if t.direction == "IN" else TT_WITHDRAWAL
        tm = TM_ATM if t.channel == "ATM cash" else TM_BRANCH
    else:
        tt, tm = TT_TRANSFER, TM_ELECTRONIC
    _el(tr, "transaction_type_code", tt)
    _el(tr, "transmode_code", tm)
    _el(tr, "amount_local", f"{t.amount_mzn:.2f}")

    acc = t.account
    holder = t.conductor or (acc.customer.person if acc.customer.kind == "retail" else acc.customer.signatories[0])
    cp_country = t.counterparty_country or "MZ"
    bank_note = f"{t.counterparty_bank} ({t.counterparty_bic})" if t.counterparty_bank else None

    if t.source == "CTR":
        if t.direction == "IN":  # cash -> our client's account
            f = _el(tr, "t_from_my_client")
            _el(f, "from_funds_code", FUNDS_CASH)
            _person(f, "from_person", holder)
            _el(f, "from_country", "MZ")
            to = _el(tr, "t_to_my_client")
            _el(to, "to_funds_code", FUNDS_ACCOUNT)
            _my_account(to, "to_account", acc, as_of, bank)
            _el(to, "to_country", "MZ")
        else:  # our client's account -> cash
            f = _el(tr, "t_from_my_client")
            _el(f, "from_funds_code", FUNDS_ACCOUNT)
            _my_account(f, "from_account", acc, as_of, bank)
            _el(f, "from_country", "MZ")
            to = _el(tr, "t_to_my_client")
            _el(to, "to_funds_code", FUNDS_CASH)
            _person(to, "to_person", holder)
            _el(to, "to_country", t.counterparty_country or "MZ")
    elif t.direction == "OUT":
        f = _el(tr, "t_from_my_client")
        _el(f, "from_funds_code", FUNDS_ACCOUNT)
        _my_account(f, "from_account", acc, as_of, bank)
        _el(f, "from_country", "MZ")
        to = _el(tr, "t_to")
        _el(to, "to_funds_code", FUNDS_ACCOUNT)
        if bank_note:
            _el(to, "to_funds_comment", f"Beneficiary bank: {bank_note}; account {t.counterparty_account}")
        _counterparty_entity(to, "to_entity", t.counterparty_name)
        _el(to, "to_country", cp_country)
    else:
        f = _el(tr, "t_from")
        _el(f, "from_funds_code", FUNDS_ACCOUNT)
        if bank_note:
            _el(f, "from_funds_comment", f"Remitter bank: {bank_note}; account {t.counterparty_account}")
        _counterparty_entity(f, "from_entity", t.counterparty_name)
        _el(f, "from_country", cp_country)
        to = _el(tr, "t_to_my_client")
        _el(to, "to_funds_code", FUNDS_ACCOUNT)
        _my_account(to, "to_account", acc, as_of, bank)
        _el(to, "to_country", "MZ")


REASONS = {
    "SINGLE": "Transacção igual ou superior ao limiar de reporte ({thr} MZN).",
    "DAILY": "Transacções fraccionadas: o total diário por conta atingiu o limiar de {thr} MZN.",
    "WEEKLY": "Transacções fraccionadas: o total semanal (segunda a sexta) por conta atingiu o limiar de {thr} MZN.",
    "MONTHLY": "Transacções fraccionadas: o total mensal por conta atingiu o limiar de {thr} MZN.",
}


def build_xml(rep: Report) -> bytes:
    bank = getattr(rep, "bank", None) or BANK
    root = etree.Element("report")
    _el(root, "rentity_id", bank["rentity_id"])
    _el(root, "rentity_branch", getattr(rep, "rentity_branch", None) or "Maputo Sede")
    _el(root, "submission_code", "E")
    _el(root, "report_code", rep.code)
    _el(root, "entity_reference", rep.id)
    if rep.replaces:
        _el(root, "prev_rejected_ref_number", rep.replaces)
    sub = getattr(rep, "submitted_at", None) or datetime.combine(rep.generated_on, datetime.min.time()).replace(hour=6, minute=12)
    _el(root, "submission_date", _dt(sub))
    _el(root, "currency_code_local", bank.get("currency", "MZN"))
    thr = SOURCES[rep.source]["single_threshold" if rep.frequency == "SINGLE" else "structured_threshold"]
    _el(root, "reason", getattr(rep, "goaml_reason", None) or REASONS[rep.frequency].format(thr=f"{thr:,.0f}".replace(",", " ")))
    for e in sorted(rep.entries, key=lambda x: (x.txn.day, x.txn.id)):
        _transaction(root, e.txn, rep.generated_on, bank)
    return etree.tostring(root, pretty_print=True, xml_declaration=True, encoding="UTF-8")


def validate(xml: bytes) -> list[str]:
    doc = etree.fromstring(xml)
    s = schema()
    if s.validate(doc):
        return []
    return [f"line {e.line}: {e.message}" for e in s.error_log][:20]
