"""
Excel → goAML 5 XML.

The workbook has four sheets the user fills in:

* Report        one goAML report: code, reporting entity, reference, dates
* Customers     every person and company, entered once and referred to by ID
* Accounts      the reporting entity's accounts involved, with holder and signatories
* Transactions  one row per transaction

Rows are checked one by one. Problems that would make the XML wrong are errors and
block generation; anything that only looks unusual (amounts that don't fit the
report code's threshold logic, for example) is a warning.
"""
from __future__ import annotations

import io
import re
from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from types import SimpleNamespace
from typing import Any

from lxml import etree
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from .engine import SOURCES
from .synthetic import Account, Customer, Person, Txn
from .xmlgen import XSD_PATH, build_xml, validate

# --------------------------------------------------------------------------- codes

CODE_INFO: dict[str, tuple[str, str]] = {}  # code -> (family, frequency)
for fam, cfg in SOURCES.items():
    for freq, code in cfg["codes"].items():
        CODE_INFO[code] = (fam, freq)
CODES = ["CTR", "DCTR", "WCTR", "MCTR", "EFT", "DEFT", "WEFT", "MEFT", "IFT", "DIFT", "WIFT", "MIFT"]
FREQ_TEXT = {
    "SINGLE": "Single transaction",
    "DAILY": "Split over a day",
    "WEEKLY": "Split over a week (Mon–Fri)",
    "MONTHLY": "Split over a month",
}
CUSTOMER_TYPES = ["Individual", "Company"]
GENDERS = ["M", "F"]
TXN_TYPES = ["Cash deposit", "Cash withdrawal", "Transfer in", "Transfer out"]
CASH_TYPES = {"Cash deposit", "Cash withdrawal"}
CHANNELS = ["Branch", "ATM"]
DEFAULT_DESCRIPTION = {
    "Cash deposit": "Depósito em numerário",
    "Cash withdrawal": "Levantamento em numerário",
    "Transfer in": "Transferência recebida",
    "Transfer out": "Transferência enviada",
}


def _xsd_enum(name: str) -> list[str]:
    x = etree.parse(str(XSD_PATH))
    ns = {"xs": "http://www.w3.org/2001/XMLSchema"}
    st = x.find(f".//xs:simpleType[@name='{name}']", ns)
    return [e.get("value") for e in st.iter(f"{{{ns['xs']}}}enumeration") if e.get("value") != "-"]


COUNTRIES = _xsd_enum("country_type")
CURRENCIES = _xsd_enum("currency_type")

# --------------------------------------------------------------------------- template spec


@dataclass
class Col:
    key: str
    title: str
    need: str  # "Required" | "Individuals" | "Companies" | "Cash" | "Transfers" | "Optional" ...
    hint: str
    width: int = 18
    kind: str = "text"  # text | date | amount | list
    options: str | None = None  # Lists sheet column letter for dropdowns


CUSTOMER_COLS = [
    Col("customer_id", "Customer ID", "Required", "Your customer number. Each ID once.", 14),
    Col("type", "Type", "Required", "Individual or Company", 13, "list", "B"),
    Col("first_name", "First name", "Individuals", "", 16),
    Col("last_name", "Last name", "Individuals", "", 16),
    Col("company_name", "Company name", "Companies", "Registered name", 28),
    Col("gender", "Gender", "Individuals", "M or F", 9, "list", "C"),
    Col("birth_date", "Birth date", "Individuals", "YYYY-MM-DD", 13, "date"),
    Col("nationality", "Nationality", "Individuals", "Country code, e.g. MZ", 12, "list", "F"),
    Col("id_number", "ID document number", "Individuals", "BI, passport or DIRE", 18),
    Col("nuit", "Tax number (NUIT)", "Required", "9 digits", 15),
    Col("incorporation_number", "Registration number", "Companies", "Commercial registry (NUEL)", 20),
    Col("business", "Business activity", "Companies", "e.g. Fisheries, Retail", 20),
    Col("phone", "Phone", "Required", "+258 ...", 16),
    Col("address", "Address", "Required", "Street and number", 30),
    Col("city", "City", "Required", "", 14),
    Col("country", "Country", "Optional", "Blank = MZ", 10, "list", "F"),
]
ACCOUNT_COLS = [
    Col("account_number", "Account number", "Required", "Each account once", 18),
    Col("holder_id", "Holder customer ID", "Required", "From the Customers sheet", 18),
    Col("branch", "Branch", "Required", "Branch that holds the account", 16),
    Col("currency", "Currency", "Optional", "Blank = MZN", 10, "list", "G"),
    Col("opened", "Opened on", "Required", "YYYY-MM-DD", 13, "date"),
    Col("balance", "Balance", "Optional", "On the submission date", 16, "amount"),
    Col("signatories", "Signatory customer IDs", "Companies", "Individuals, separated by ;  First one is the primary", 30),
]
TXN_COLS = [
    Col("transaction_id", "Transaction ID", "Required", "Core banking reference", 16),
    Col("date", "Date", "Required", "YYYY-MM-DD", 13, "date"),
    Col("account_number", "Account number", "Required", "From the Accounts sheet", 18),
    Col("type", "Type", "Required", "Cash deposit, Cash withdrawal, Transfer in, Transfer out", 17, "list", "D"),
    Col("channel", "Channel", "Cash", "Branch or ATM. Blank = Branch", 11, "list", "E"),
    Col("amount", "Amount (MZN)", "Required", "In meticais", 16, "amount"),
    Col("description", "Description", "Optional", "Blank = standard wording", 26),
    Col("conducted_by", "Conducted by (customer ID)", "Optional", "Cash only: who handled the cash, if not the holder", 22),
    Col("cp_name", "Counterparty name", "Transfers", "Who sent or received the money", 26),
    Col("cp_bank", "Counterparty bank", "Optional", "", 22),
    Col("cp_bic", "Counterparty SWIFT/BIC", "International", "8 or 11 characters", 16),
    Col("cp_account", "Counterparty account", "Optional", "Account or IBAN", 20),
    Col("cp_country", "Counterparty country", "Transfers", "Country code. Blank = MZ", 14, "list", "F"),
]
REPORT_FIELDS = [
    Col("report_code", "Report code", "Required", "The goAML code. Sets which transactions belong and the threshold logic.", 0, "list", "A"),
    Col("entity_id", "Reporting entity ID", "Required", "The number GIFIM assigned to your institution in goAML.", 0),
    Col("institution", "Institution name", "Required", "As registered with GIFIM.", 0),
    Col("swift", "Institution SWIFT/BIC", "Required", "8 or 11 characters.", 0),
    Col("branch", "Reporting branch", "Required", "Usually head office.", 0),
    Col("reference", "Entity reference", "Optional", "Your reference for this report. Blank: <code>.<YYYYMMDD>-01", 0),
    Col("submission_date", "Submission date", "Optional", "YYYY-MM-DD. Blank: today.", 0, "date"),
    Col("replaces", "Replaces rejected report", "Optional", "Only when this report corrects one the FIU rejected: its reference.", 0),
    Col("reason", "Reason", "Optional", "Blank: the standard wording for the report code.", 0),
]
SHEETS = {"Customers": CUSTOMER_COLS, "Accounts": ACCOUNT_COLS, "Transactions": TXN_COLS}
FIRST_DATA_ROW = 3  # row 1 titles, row 2 guidance

# Brand
OBSIDIAN, NAVY, GOLD, SLATE, MIST = "080A0F", "0B1120", "C9A84C", "1C2533", "5B6577"
F_HEAD = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
F_HEAD_REQ = Font(name="Calibri", bold=True, color=GOLD, size=11)
F_HINT = Font(name="Calibri", italic=True, color=MIST, size=9)
F_BODY = Font(name="Calibri", size=11)
FILL_HEAD = PatternFill("solid", fgColor=NAVY)
FILL_HINT = PatternFill("solid", fgColor="EEF1F5")
FILL_SAMPLE = PatternFill("solid", fgColor="FBF7EC")
THIN = Side(style="thin", color="D5DAE1")


def _sample() -> dict[str, Any]:
    """A filled example: a daily split cash report (DCTR). Every name is fictional."""
    return {
        "Report": {
            "report_code": "DCTR", "entity_id": 9999, "institution": "Kairos Bank Mozambique S.A.", "swift": "KAIRSMZM",
            "branch": "Maputo Sede", "reference": "", "submission_date": date(2026, 12, 16), "replaces": "", "reason": "",
        },
        "Customers": [
            ["C10021", "Individual", "Amélia", "Nhantumbo", "", "F", date(1984, 3, 12), "MZ", "110100234567B", "400123457", "", "", "+258 84 512 3301", "Av. Eduardo Mondlane 1123", "Maputo", "MZ"],
            ["C20450", "Company", "", "", "Maré Alta Pescas, Lda", "", None, "", "", "400987654", "100234871", "Fisheries", "+258 21 300 410", "Rua da Marginal 45", "Maputo", "MZ"],
            ["C20451", "Individual", "Jorge", "Cumbe", "", "M", date(1977, 9, 2), "MZ", "110300887123C", "400556677", "", "", "+258 82 300 4455", "Rua do Bagamoyo 210", "Maputo", "MZ"],
            ["C30988", "Individual", "Fátima", "Mabunda", "", "F", date(1993, 1, 25), "MZ", "110500112233A", "400778899", "", "", "+258 86 771 2020", "Bairro do Jardim, Q. 12", "Maputo", "MZ"],
        ],
        "Accounts": [
            ["0010458812001", "C10021", "Polana", "MZN", date(2019, 5, 6), 184_250.00, ""],
            ["0010702236001", "C20450", "Maputo Sede", "MZN", date(2021, 2, 15), 2_310_400.50, "C20451"],
        ],
        "Transactions": [
            ["T0091201", date(2026, 12, 15), "0010458812001", "Cash deposit", "Branch", 98_000.00, "", "", "", "", "", "", ""],
            ["T0091265", date(2026, 12, 15), "0010458812001", "Cash deposit", "Branch", 87_500.00, "", "", "", "", "", "", ""],
            ["T0091307", date(2026, 12, 15), "0010458812001", "Cash deposit", "ATM", 76_000.00, "", "", "", "", "", "", ""],
            ["T0091340", date(2026, 12, 15), "0010702236001", "Cash deposit", "Branch", 149_000.00, "Receitas de venda de pescado", "C30988", "", "", "", "", ""],
            ["T0091388", date(2026, 12, 15), "0010702236001", "Cash deposit", "Branch", 138_700.00, "Receitas de venda de pescado", "C30988", "", "", "", "", ""],
        ],
    }


def _header(ws, cols: list[Col]) -> None:
    for i, c in enumerate(cols, start=1):
        req = c.need == "Required"
        h = ws.cell(row=1, column=i, value=c.title)
        h.font = F_HEAD_REQ if req else F_HEAD
        h.fill = FILL_HEAD
        h.alignment = Alignment(vertical="center", wrap_text=True)
        g = ws.cell(row=2, column=i, value=f"{c.need}. {c.hint}".strip(". ").strip() if c.hint else c.need)
        g.font = F_HINT
        g.fill = FILL_HINT
        g.alignment = Alignment(vertical="top", wrap_text=True)
        ws.column_dimensions[get_column_letter(i)].width = c.width
    ws.row_dimensions[1].height = 30
    ws.row_dimensions[2].height = 42
    ws.freeze_panes = "B3"


def _formats(ws, cols: list[Col], rows: int = 2000) -> None:
    for i, c in enumerate(cols, start=1):
        letter = get_column_letter(i)
        fmt = {"date": "yyyy-mm-dd", "amount": "#,##0.00"}.get(c.kind, "@")
        for r in range(FIRST_DATA_ROW, FIRST_DATA_ROW + 300):  # styles for the first rows people type in
            ws.cell(row=r, column=i).number_format = fmt
        if c.options:
            n = {"A": len(CODES), "B": 2, "C": 2, "D": 4, "E": 2, "F": len(COUNTRIES), "G": len(CURRENCIES)}[c.options]
            dv = DataValidation(type="list", formula1=f"=Lists!${c.options}$2:${c.options}${n + 1}", allow_blank=True,
                                showErrorMessage=True, errorTitle="Not in the list", error=f"Choose a value from the list for {c.title}.")
            ws.add_data_validation(dv)
            dv.add(f"{letter}{FIRST_DATA_ROW}:{letter}{rows}")


def _lists(wb: Workbook) -> None:
    ws = wb.create_sheet("Lists")
    cols = {"A": ("Report codes", CODES), "B": ("Customer types", CUSTOMER_TYPES), "C": ("Gender", GENDERS),
            "D": ("Transaction types", TXN_TYPES), "E": ("Channels", CHANNELS), "F": ("Countries", COUNTRIES), "G": ("Currencies", CURRENCIES)}
    for letter, (title, values) in cols.items():
        ws[f"{letter}1"] = title
        ws[f"{letter}1"].font = Font(bold=True)
        for i, v in enumerate(values, start=2):
            ws[f"{letter}{i}"] = v
    ws.sheet_state = "hidden"


def _readme(wb: Workbook, sample: bool) -> None:
    ws = wb.active
    ws.title = "Read me"
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 3
    ws.column_dimensions["B"].width = 26
    ws.column_dimensions["C"].width = 92
    r = 2

    def line(text: str, font: Font | None = None, col: str = "B", height: float | None = None) -> None:
        nonlocal r
        c = ws[f"{col}{r}"]
        c.value = text
        c.font = font or F_BODY
        c.alignment = Alignment(wrap_text=True, vertical="top")
        if height:
            ws.row_dimensions[r].height = height
        if col == "B":
            ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=3)
        r += 1

    def pair(a: str, b: str, bold: bool = False, height: float | None = None) -> None:
        nonlocal r
        ws[f"B{r}"] = a
        ws[f"B{r}"].font = Font(bold=True, color=NAVY if not bold else OBSIDIAN)
        ws[f"C{r}"] = b
        ws[f"C{r}"].font = F_BODY
        for col in "BC":
            ws[f"{col}{r}"].alignment = Alignment(wrap_text=True, vertical="top")
            ws[f"{col}{r}"].border = Border(bottom=THIN)
        if height:
            ws.row_dimensions[r].height = height
        r += 1

    line("Kairos Lex", Font(bold=True, size=22, color=OBSIDIAN), height=34)
    line("Turn a filled workbook into a goAML 5 report for GIFIM.", Font(size=12, color=MIST))
    if sample:
        line("This is a filled sample: a daily split cash report (DCTR). Every name, number and amount is fictional.",
             Font(italic=True, color="8A6D1E"))
    r += 1
    line("How to use it", Font(bold=True, size=13, color=OBSIDIAN))
    pair("1. Report", "Choose the report code and fill in your institution's goAML details. One workbook makes one report.")
    pair("2. Customers", "Every person and company involved: account holders, company signatories, and anyone who handled cash for someone else. Enter each once.")
    pair("3. Accounts", "Each of your accounts in the report, with its holder. Company accounts list their signatories by customer ID.")
    pair("4. Transactions", "One row per transaction, linked to an account. Transfers also need the counterparty.")
    pair("5. Upload", "In Kairos Lex, open 'Generate from Excel', upload the file, fix anything it lists, then download the XML.")
    r += 1
    line("Reading the columns", Font(bold=True, size=13, color=OBSIDIAN))
    pair("Gold title", "Required on every row.")
    pair("White title", "Required only where row 2 says so (Individuals, Companies, Cash, Transfers, International), or optional.")
    pair("Row 2", "Guidance. Start typing on row 3. Leave rows 1 and 2 as they are.")
    pair("Dates", "YYYY-MM-DD, or a date typed into Excel normally.")
    pair("Codes", "Countries and currencies use ISO codes (MZ, ZA, PT; MZN, USD). The dropdowns list every code goAML accepts.")
    r += 1
    line("Which transactions fit which code", Font(bold=True, size=13, color=OBSIDIAN))
    pair("CTR, DCTR, WCTR, MCTR", "Cash deposits and withdrawals. Threshold MZN 250 000.")
    pair("EFT, DEFT, WEFT, MEFT", "Domestic electronic transfers. Threshold MZN 750 000. Counterparty country MZ.")
    pair("IFT, DIFT, WIFT, MIFT", "International (SWIFT) transfers. Threshold MZN 750 000. Counterparty SWIFT/BIC and country required.")
    pair("No prefix (CTR, EFT, IFT)", "Single transactions, each at or above the threshold.")
    pair("D, W, M prefix", "Split activity: two or more transactions on one account, each below the threshold, together reaching it within a day, a week (Monday to Friday) or a month.", height=32)
    r += 1
    line("Checks", Font(bold=True, size=13, color=OBSIDIAN))
    line("Kairos Lex checks every row before it builds anything. Errors (a missing birth date, an unknown account) must be fixed. "
         "Warnings (an amount that doesn't fit the code's threshold logic) are shown, but you decide. "
         "The XML is checked against the official goAML 5.0.2 schema before you can download it.", height=48, col="B")


def build_template(sample: bool = False) -> bytes:
    wb = Workbook()
    _readme(wb, sample)
    data = _sample() if sample else None

    ws = wb.create_sheet("Report")
    ws.sheet_view.showGridLines = False
    for i, (t, w) in enumerate([("Field", 26), ("Value", 34), ("Notes", 70)], start=1):
        c = ws.cell(row=1, column=i, value=t)
        c.font, c.fill = F_HEAD, FILL_HEAD
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.cell(row=2, column=1, value="Fill in column B only.").font = F_HINT
    for r, f in enumerate(REPORT_FIELDS, start=FIRST_DATA_ROW):
        a = ws.cell(row=r, column=1, value=f.title)
        a.font = Font(bold=True, color="8A6D1E" if f.need == "Required" else NAVY)
        v = ws.cell(row=r, column=2, value=(data["Report"][f.key] or None) if data else None)
        v.number_format = "yyyy-mm-dd" if f.kind == "date" else "@"
        v.border = Border(bottom=THIN, top=THIN, left=THIN, right=THIN)
        if data:
            v.fill = FILL_SAMPLE
        n = ws.cell(row=r, column=3, value=f"{f.need}. {f.hint}")
        n.font = Font(color=MIST, size=10)
        n.alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[r].height = 22
    dv = DataValidation(type="list", formula1=f"=Lists!$A$2:$A${len(CODES) + 1}", allow_blank=False)
    ws.add_data_validation(dv)
    dv.add(f"B{FIRST_DATA_ROW}")

    for name, cols in SHEETS.items():
        ws = wb.create_sheet(name)
        _header(ws, cols)
        _formats(ws, cols)
        if data:
            for r, row in enumerate(data[name], start=FIRST_DATA_ROW):
                for i, v in enumerate(row, start=1):
                    c = ws.cell(row=r, column=i, value=v if v != "" else None)
                    c.fill = FILL_SAMPLE
    _lists(wb)
    wb.active = 0
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def spec() -> dict[str, Any]:
    def cols(cs: list[Col]) -> list[dict[str, str]]:
        return [{"title": c.title, "need": c.need, "hint": c.hint} for c in cs]
    return {
        "sheets": [
            {"name": "Report", "what": "One goAML report: the code, your institution's goAML details and the reference.", "columns": cols(REPORT_FIELDS)},
            {"name": "Customers", "what": "Every person and company involved, each entered once.", "columns": cols(CUSTOMER_COLS)},
            {"name": "Accounts", "what": "Your accounts in the report, with holder and, for companies, signatories.", "columns": cols(ACCOUNT_COLS)},
            {"name": "Transactions", "what": "One row per transaction, linked to an account.", "columns": cols(TXN_COLS)},
        ],
        "codes": [{"code": c, "family": CODE_INFO[c][0], "method": FREQ_TEXT[CODE_INFO[c][1]],
                   "threshold": SOURCES[CODE_INFO[c][0]]["single_threshold"]} for c in CODES],
    }

# --------------------------------------------------------------------------- reading


@dataclass
class Issue:
    level: str  # error | warning
    sheet: str
    row: int | None
    column: str | None
    message: str

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__


@dataclass
class Result:
    issues: list[Issue] = field(default_factory=list)
    summary: dict[str, Any] = field(default_factory=dict)
    preview: list[dict[str, Any]] = field(default_factory=list)
    report: Any = None
    xml: bytes | None = None
    xml_errors: list[str] = field(default_factory=list)
    filename: str = "report.xml"

    def err(self, sheet: str, row: int | None, column: str | None, message: str) -> None:
        self.issues.append(Issue("error", sheet, row, column, message))

    def warn(self, sheet: str, row: int | None, column: str | None, message: str) -> None:
        self.issues.append(Issue("warning", sheet, row, column, message))

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.level == "error"]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.level == "warning"]


def _text(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m-%d")
    return str(v).strip()


def _date(v: Any) -> date | None:
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    raise ValueError(s)


def _num(v: Any) -> float | None:
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = re.sub(r"[\s\u00a0]|MZN|MT", "", str(v), flags=re.I)
    if "," in s and "." in s:
        s = s.replace(",", "") if s.rfind(".") > s.rfind(",") else s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".") if len(s.split(",")[-1]) <= 2 else s.replace(",", "")
    return float(s)


def _norm(h: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", _text(h).lower())


def _rows(ws, cols: list[Col], res: Result) -> list[tuple[int, dict[str, Any]]]:
    header = {_norm(c.value): c.column for c in ws[1] if c.value}
    where: dict[str, int] = {}
    for c in cols:
        idx = header.get(_norm(c.title))
        if idx is None:
            if c.need != "Optional":
                res.err(ws.title, 1, c.title, f"Column '{c.title}' is missing. Download a fresh template and copy your rows into it.")
            continue
        where[c.key] = idx
    out = []
    for r in range(FIRST_DATA_ROW, ws.max_row + 1):
        vals = {k: ws.cell(row=r, column=i).value for k, i in where.items()}
        if all(v is None or _text(v) == "" for v in vals.values()):
            continue
        out.append((r, vals))
    return out


def _thr(n: float) -> str:
    return f"MZN {n:,.0f}".replace(",", " ")


def read(data: bytes, today: date | None = None) -> Result:
    res = Result()
    today = today or date.today()
    try:
        wb = load_workbook(io.BytesIO(data), data_only=True, read_only=False)
    except Exception:
        res.err("File", None, None, "This isn't a readable .xlsx workbook. Save it as Excel Workbook (.xlsx) and upload it again.")
        return res
    for name in ["Report", *SHEETS]:
        if name not in wb.sheetnames:
            res.err(name, None, None, f"The '{name}' sheet is missing. Start from the Kairos Lex template.")
    if res.errors:
        return res

    # ---- Report
    ws = wb["Report"]
    labels = {_norm(ws.cell(row=r, column=1).value): r for r in range(1, ws.max_row + 1)}
    rep: dict[str, Any] = {}
    rep_row: dict[str, int] = {}
    for f in REPORT_FIELDS:
        r = labels.get(_norm(f.title))
        if r is None:
            if f.need == "Required":
                res.err("Report", None, f.title, f"'{f.title}' is missing from column A.")
            continue
        rep[f.key] = ws.cell(row=r, column=2).value
        rep_row[f.key] = r

    code = _text(rep.get("report_code")).upper()
    fam = freq = None
    if not code:
        res.err("Report", rep_row.get("report_code"), "Report code", "Choose a report code.")
    elif code not in CODE_INFO:
        res.err("Report", rep_row.get("report_code"), "Report code", f"'{code}' isn't one of {', '.join(CODES)}.")
    else:
        fam, freq = CODE_INFO[code]
    entity_id = _text(rep.get("entity_id"))
    if not entity_id:
        res.err("Report", rep_row.get("entity_id"), "Reporting entity ID", "Enter your goAML reporting entity ID.")
    elif not entity_id.isdigit():
        res.err("Report", rep_row.get("entity_id"), "Reporting entity ID", "Use digits only.")
    institution = _text(rep.get("institution"))
    if not institution:
        res.err("Report", rep_row.get("institution"), "Institution name", "Enter your institution's name.")
    swift = _text(rep.get("swift")).upper()
    if not re.fullmatch(r"[A-Z0-9]{8}([A-Z0-9]{3})?", swift):
        res.err("Report", rep_row.get("swift"), "Institution SWIFT/BIC", "Enter an 8 or 11 character SWIFT/BIC.")
    rbranch = _text(rep.get("branch"))
    if not rbranch:
        res.err("Report", rep_row.get("branch"), "Reporting branch", "Enter the reporting branch.")
    try:
        sub_date = _date(rep.get("submission_date")) or today
    except ValueError:
        res.err("Report", rep_row.get("submission_date"), "Submission date", "Use YYYY-MM-DD.")
        sub_date = today
    reference = _text(rep.get("reference")) or (f"{code}.{sub_date:%Y%m%d}-01" if code else "")
    replaces = _text(rep.get("replaces")) or None
    reason = _text(rep.get("reason")) or None

    # ---- Customers
    persons: dict[str, Person] = {}
    companies: dict[str, Customer] = {}
    cust_row: dict[str, int] = {}
    for r, v in _rows(wb["Customers"], CUSTOMER_COLS, res):
        S = "Customers"
        cid = _text(v.get("customer_id"))
        if not cid:
            res.err(S, r, "Customer ID", "Enter a customer ID.")
            continue
        if cid in cust_row:
            res.err(S, r, "Customer ID", f"{cid} is already on row {cust_row[cid]}. Enter each customer once.")
            continue
        cust_row[cid] = r
        kind = _text(v.get("type")).capitalize()
        if kind not in CUSTOMER_TYPES:
            res.err(S, r, "Type", "Choose Individual or Company.")
            continue
        country = (_text(v.get("country")) or "MZ").upper()
        if country not in COUNTRIES:
            res.err(S, r, "Country", f"'{country}' isn't a country code goAML accepts.")
        nuit = re.sub(r"\s", "", _text(v.get("nuit")))
        if not nuit:
            res.err(S, r, "Tax number (NUIT)", "Enter the NUIT.")
        elif not re.fullmatch(r"\d{9}", nuit):
            res.warn(S, r, "Tax number (NUIT)", f"'{nuit}' isn't 9 digits. Check it.")
        for key, title in [("phone", "Phone"), ("address", "Address"), ("city", "City")]:
            if not _text(v.get(key)):
                res.err(S, r, title, f"Enter the {title.lower()}.")
        phone, address, city = _text(v.get("phone")), _text(v.get("address")), _text(v.get("city"))

        if kind == "Individual":
            first, last = _text(v.get("first_name")), _text(v.get("last_name"))
            if not first:
                res.err(S, r, "First name", "Individuals need a first name.")
            if not last:
                res.err(S, r, "Last name", "Individuals need a last name.")
            gender = _text(v.get("gender")).upper()[:1]
            if gender not in GENDERS:
                res.err(S, r, "Gender", "Choose M or F.")
            try:
                bd = _date(v.get("birth_date"))
                if bd is None:
                    res.err(S, r, "Birth date", "Individuals need a birth date.")
                elif bd >= today or bd.year < today.year - 120:
                    res.err(S, r, "Birth date", f"{bd:%Y-%m-%d} isn't a plausible birth date.")
            except ValueError:
                res.err(S, r, "Birth date", "Use YYYY-MM-DD.")
                bd = None
            nat = _text(v.get("nationality")).upper()
            if not nat:
                res.err(S, r, "Nationality", "Individuals need a nationality.")
            elif nat not in COUNTRIES:
                res.err(S, r, "Nationality", f"'{nat}' isn't a country code goAML accepts.")
            idn = _text(v.get("id_number"))
            if not idn:
                res.err(S, r, "ID document number", "Individuals need an ID document number.")
            persons[cid] = Person(first, last, gender or "-", bd, nat, idn, phone or "-", address, city, nuit, country)
        else:
            name = _text(v.get("company_name"))
            if not name:
                res.err(S, r, "Company name", "Companies need a name.")
            inc = _text(v.get("incorporation_number"))
            if not inc:
                res.err(S, r, "Registration number", "Companies need a registration number.")
            biz = _text(v.get("business"))
            if not biz:
                res.err(S, r, "Business activity", "Companies need a business activity.")
            companies[cid] = Customer(cid, "corporate", name, city, "", biz, nuit, inc, None, [], address=address, phone=phone, country=country)

    # ---- Accounts
    accounts: dict[str, Account] = {}
    acc_row: dict[str, int] = {}
    for r, v in _rows(wb["Accounts"], ACCOUNT_COLS, res):
        S = "Accounts"
        num = _text(v.get("account_number"))
        if not num:
            res.err(S, r, "Account number", "Enter the account number.")
            continue
        if num in acc_row:
            res.err(S, r, "Account number", f"{num} is already on row {acc_row[num]}.")
            continue
        acc_row[num] = r
        hid = _text(v.get("holder_id"))
        branch = _text(v.get("branch"))
        if not branch:
            res.err(S, r, "Branch", "Enter the branch.")
        cur = (_text(v.get("currency")) or "MZN").upper()
        if cur not in CURRENCIES:
            res.err(S, r, "Currency", f"'{cur}' isn't a currency code goAML accepts.")
        try:
            opened = _date(v.get("opened"))
            if opened is None:
                res.err(S, r, "Opened on", "Enter the date the account was opened.")
        except ValueError:
            res.err(S, r, "Opened on", "Use YYYY-MM-DD.")
            opened = None
        try:
            bal = _num(v.get("balance")) or 0.0
        except ValueError:
            res.err(S, r, "Balance", "Enter a number.")
            bal = 0.0
        sig_ids = [s.strip() for s in re.split(r"[;,\n]", _text(v.get("signatories"))) if s.strip()]
        sigs: list[Person] = []
        for s in sig_ids:
            if s in persons:
                sigs.append(persons[s])
            elif s in companies:
                res.err(S, r, "Signatory customer IDs", f"{s} is a company. Signatories must be individuals.")
            else:
                res.err(S, r, "Signatory customer IDs", f"{s} isn't on the Customers sheet.")
        if hid in persons:
            holder = Customer(hid, "retail", f"{persons[hid].first_name} {persons[hid].last_name}", persons[hid].city, branch,
                              None, persons[hid].nuit, None, persons[hid])
            if sig_ids and sig_ids != [hid]:
                res.warn(S, r, "Signatory customer IDs", "Individual accounts report the holder only. These signatories are left out.")
        elif hid in companies:
            if not sig_ids:
                res.err(S, r, "Signatory customer IDs", "Company accounts need at least one signatory.")
            holder = replace(companies[hid], branch=branch, signatories=sigs)
        else:
            res.err(S, r, "Holder customer ID", f"'{hid}' isn't on the Customers sheet." if hid else "Enter the holder's customer ID.")
            continue
        corp = holder.kind == "corporate"
        accounts[num] = Account(num, num, holder, cur, branch, opened or today, bal,
                                "ACM2" if corp else "ACM1", "ATM2" if corp else "ATM1", "upload")

    # ---- Transactions
    txns: list[tuple[int, Txn]] = []
    txn_row: dict[str, int] = {}
    for r, v in _rows(wb["Transactions"], TXN_COLS, res):
        S = "Transactions"
        tid = _text(v.get("transaction_id"))
        if not tid:
            res.err(S, r, "Transaction ID", "Enter the transaction ID.")
            continue
        if tid in txn_row:
            res.err(S, r, "Transaction ID", f"{tid} is already on row {txn_row[tid]}.")
            continue
        txn_row[tid] = r
        try:
            day = _date(v.get("date"))
            if day is None:
                res.err(S, r, "Date", "Enter the transaction date.")
            elif day > sub_date:
                res.err(S, r, "Date", f"{day:%Y-%m-%d} is after the submission date.")
        except ValueError:
            res.err(S, r, "Date", "Use YYYY-MM-DD.")
            day = None
        num = _text(v.get("account_number"))
        acc = accounts.get(num)
        if acc is None:
            res.err(S, r, "Account number", f"'{num}' isn't on the Accounts sheet." if num else "Enter the account number.")
        ttype = next((t for t in TXN_TYPES if t.lower() == _text(v.get("type")).lower()), None)
        if ttype is None:
            res.err(S, r, "Type", "Choose Cash deposit, Cash withdrawal, Transfer in or Transfer out.")
        try:
            amount = _num(v.get("amount"))
            if amount is None or amount <= 0:
                res.err(S, r, "Amount (MZN)", "Enter an amount above zero.")
        except ValueError:
            res.err(S, r, "Amount (MZN)", "Enter a number, e.g. 98000.00")
            amount = None
        is_cash = ttype in CASH_TYPES
        if fam and ttype:
            if fam == "CTR" and not is_cash:
                res.err(S, r, "Type", f"{code} reports cash. {ttype} belongs in an EFT or IFT report.")
            if fam in ("EFT", "IFT") and is_cash:
                res.err(S, r, "Type", f"{code} reports transfers. {ttype} belongs in a CTR report.")
        channel = (_text(v.get("channel")) or "Branch").capitalize() if is_cash else ""
        if is_cash and channel.upper() == "ATM":
            channel = "ATM"
        if is_cash and channel not in CHANNELS:
            res.err(S, r, "Channel", "Choose Branch or ATM.")
        if acc and opened_after(acc, day):
            res.warn(S, r, "Date", f"Before account {acc.number} was opened ({acc.opened:%Y-%m-%d}).")

        conductor = None
        cid = _text(v.get("conducted_by"))
        if cid:
            if not is_cash:
                res.warn(S, r, "Conducted by (customer ID)", "Only used for cash. Left out.")
            elif cid in persons:
                conductor = persons[cid]
            elif cid in companies:
                res.err(S, r, "Conducted by (customer ID)", f"{cid} is a company. Cash is handled by a person.")
            else:
                res.err(S, r, "Conducted by (customer ID)", f"{cid} isn't on the Customers sheet.")

        cp_name, cp_bank = _text(v.get("cp_name")), _text(v.get("cp_bank")) or None
        cp_bic = _text(v.get("cp_bic")).upper() or None
        cp_acc = _text(v.get("cp_account")) or None
        cp_country = (_text(v.get("cp_country")) or ("MZ" if fam != "IFT" else "")).upper() or None
        if not is_cash and ttype:
            if not cp_name:
                res.err(S, r, "Counterparty name", "Transfers need the counterparty's name.")
            if fam == "IFT":
                if not cp_bic:
                    res.err(S, r, "Counterparty SWIFT/BIC", "International transfers need the counterparty bank's SWIFT/BIC.")
                if not cp_country:
                    res.err(S, r, "Counterparty country", "International transfers need the counterparty country.")
                elif cp_country == "MZ":
                    res.warn(S, r, "Counterparty country", "MZ for an international transfer. Check it, or use an EFT code.")
            elif fam == "EFT" and cp_country and cp_country != "MZ":
                res.warn(S, r, "Counterparty country", f"{cp_country} for a domestic transfer. Check it, or use an IFT code.")
            if cp_bic and not re.fullmatch(r"[A-Z0-9]{8}([A-Z0-9]{3})?", cp_bic):
                res.err(S, r, "Counterparty SWIFT/BIC", "Use 8 or 11 characters.")
            if cp_country and cp_country not in COUNTRIES:
                res.err(S, r, "Counterparty country", f"'{cp_country}' isn't a country code goAML accepts.")
            if cp_bic and not cp_bank:
                cp_bank = cp_bic
        if acc is None or day is None or ttype is None or amount is None:
            continue
        direction = "IN" if ttype in ("Cash deposit", "Transfer in") else "OUT"
        txns.append((r, Txn(
            tid, acc, day, fam or "CTR", ("ATM cash" if channel == "ATM" else "Branch cash") if is_cash else "Transfer",
            direction, round(amount, 2), acc.currency, round(amount, 2),
            "" if is_cash else cp_name, None if is_cash else cp_bank, None if is_cash else cp_bic,
            cp_country if not is_cash else None, None if is_cash else cp_acc,
            "Abroad" if (cp_country and cp_country != "MZ") else "Domestic",
            _text(v.get("description")) or DEFAULT_DESCRIPTION[ttype], conductor,
        )))

    if not txn_row and not any(i.sheet == "Transactions" for i in res.errors):
        res.err("Transactions", None, None, "There are no transactions. Add at least one row from row 3.")

    # ---- Threshold logic (warnings)
    if fam and txns:
        thr = SOURCES[fam]["single_threshold"]
        if freq == "SINGLE":
            for r, t in txns:
                if t.amount_mzn < thr:
                    res.warn("Transactions", r, "Amount (MZN)", f"Below the {_thr(thr)} threshold. {code} holds single transactions at or above it; split activity uses D{code}, W{code} or M{code}.")
        else:
            by_acc: dict[str, list[tuple[int, Txn]]] = defaultdict(list)
            for r, t in txns:
                by_acc[t.account.number].append((r, t))
                if t.amount_mzn >= thr:
                    res.warn("Transactions", r, "Amount (MZN)", f"At or above the {_thr(thr)} threshold on its own: normally reported as {SOURCES[fam]['codes']['SINGLE']}, not as split activity.")
            for num, rows in by_acc.items():
                first_row = rows[0][0]
                total = sum(t.amount_mzn for _, t in rows)
                if len(rows) < 2:
                    res.warn("Transactions", first_row, "Account number", f"Account {num} has one transaction. Split activity needs at least two.")
                if total < thr:
                    res.warn("Transactions", first_row, "Amount (MZN)", f"Account {num} totals {_thr(total)}, below the {_thr(thr)} threshold.")
                days = sorted({t.day for _, t in rows})
                if freq == "DAILY" and len(days) > 1:
                    res.warn("Transactions", first_row, "Date", f"Account {num} spans {len(days)} days. {code} covers one day.")
                if freq == "WEEKLY":
                    if len({d.isocalendar()[:2] for d in days}) > 1:
                        res.warn("Transactions", first_row, "Date", f"Account {num} spans more than one week. {code} covers Monday to Friday of one week.")
                    if any(d.weekday() > 4 for d in days):
                        res.warn("Transactions", first_row, "Date", f"Account {num} has weekend transactions. Weeks run Monday to Friday.")
                if freq == "MONTHLY" and len({(d.year, d.month) for d in days}) > 1:
                    res.warn("Transactions", first_row, "Date", f"Account {num} spans more than one month. {code} covers one calendar month.")

    # ---- Summary and preview
    if txns:
        ts = [t for _, t in txns]
        res.summary = {
            "code": code, "family": fam, "method": FREQ_TEXT.get(freq or "", ""),
            "threshold": SOURCES[fam]["single_threshold"] if fam else None,
            "reference": reference, "institution": institution, "submission_date": sub_date.isoformat(),
            "transactions": len(ts), "total_mzn": round(sum(t.amount_mzn for t in ts), 2),
            "accounts": len({t.account.number for t in ts}), "customers": len(cust_row),
            "period_start": min(t.day for t in ts).isoformat(), "period_end": max(t.day for t in ts).isoformat(),
        }
        res.preview = [{
            "row": r, "id": t.id, "date": t.day.isoformat(), "account": t.account.number, "holder": t.account.customer.name,
            "type": {"IN": "in", "OUT": "out"}[t.direction], "kind": ("Cash deposit" if t.direction == "IN" else "Cash withdrawal") if t.channel.endswith("cash") else ("Transfer in" if t.direction == "IN" else "Transfer out"),
            "amount": t.amount_mzn, "counterparty": t.counterparty_name or (f"{t.conductor.first_name} {t.conductor.last_name}" if t.conductor else ""),
        } for r, t in txns[:200]]

    if res.errors or not fam:
        return res

    # ---- Build and validate the XML
    rep_obj = SimpleNamespace(
        id=reference, code=code, source=fam, frequency=freq, generated_on=sub_date, replaces=replaces,
        goaml_reason=reason, rentity_branch=rbranch,
        submitted_at=datetime.combine(sub_date, datetime.now().time().replace(microsecond=0)) if sub_date == today else datetime.combine(sub_date, datetime.min.time()).replace(hour=9),
        bank={"name": institution, "swift": swift, "country": "MZ", "rentity_id": int(entity_id), "currency": "MZN"},
        entries=[SimpleNamespace(txn=t) for _, t in txns],
    )
    res.report = rep_obj
    res.xml = build_xml(rep_obj)  # type: ignore[arg-type]
    res.xml_errors = validate(res.xml)
    res.filename = re.sub(r"[^A-Za-z0-9._-]", "_", reference) + ".xml"
    return res


def opened_after(acc: Account, day: date | None) -> bool:
    return bool(day and acc.opened and acc.opened > day)
