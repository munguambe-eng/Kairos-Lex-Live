const nf0 = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 0 });
const nf1 = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 1 });

export const int = (n: number) => nf0.format(n);

/** MZN in compact form: 1.64bn, 21.3m, 412k. */
export function mzn(n: number, unit = true): string {
  const a = Math.abs(n);
  let s: string;
  if (a >= 1e9) s = `${(n / 1e9).toFixed(2)}bn`;
  else if (a >= 1e6) s = `${(n / 1e6).toFixed(a >= 1e8 ? 0 : 1).replace(/\.0$/, "")}m`;
  else if (a >= 1e3) s = `${nf0.format(n / 1e3)}k`;
  else s = nf0.format(n);
  return unit ? `MZN ${s}` : s;
}

export const mznFull = (n: number) => `MZN ${new Intl.NumberFormat("en-GB", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(n)}`;
export const pct = (n: number) => `${nf1.format(n * 100)}%`;

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export function day(iso: string, withYear = false): string {
  const [y, m, d] = iso.split("-").map(Number);
  return `${d} ${MONTHS[m - 1]}${withYear ? ` ${y}` : ""}`;
}
export function weekday(iso: string): string {
  return new Date(iso + "T12:00:00").toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
}

export const FREQ_LABEL: Record<string, string> = {
  SINGLE: "Single transaction",
  DAILY: "Split over a day",
  WEEKLY: "Split over a week",
  MONTHLY: "Split over a month",
};

export function periodLabel(freq: string, start: string, end: string, label: string): string {
  if (freq === "WEEKLY") return `Week of ${day(start)}–${day(end, true)}`;
  if (freq === "MONTHLY") {
    const [y, m] = [label.slice(0, 4), Number(label.slice(4, 6))];
    return `${["January","February","March","April","May","June","July","August","September","October","November","December"][m - 1]} ${y}`;
  }
  return day(start, true);
}
