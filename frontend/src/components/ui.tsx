import { useEffect, useRef, type ReactNode } from "react";
import type { Source } from "../api";
import { FAMILY } from "../theme";

export function KMark({ size = 26 }: { size?: number }) {
  return (
    <svg viewBox="-12 -12 60 74" width={(size * 60) / 74} height={size} aria-hidden="true">
      <g fill="none" stroke="#C9A84C" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round">
        <path d="M4 2V48M4 25L34 2M4 25L34 48" />
      </g>
      <circle cx="4" cy="25" r="4.6" fill="#C9A84C" />
    </svg>
  );
}

const ICONS: Record<string, ReactNode> = {
  overview: <path d="M3 12h4l3-8 4 16 3-8h4" />,
  reports: <><path d="M6 3h9l4 4v14H6z" /><path d="M14 3v5h5M9 13h7M9 17h7" /></>,
  held: <><circle cx="12" cy="12" r="9" /><path d="M10 9v6M14 9v6" /></>,
  risk: <><path d="M4 19h16" /><path d="M6 16l4-5 3 3 5-7" /><circle cx="18" cy="7" r="1.6" /></>,
  rules: <><path d="M5 4h11a3 3 0 013 3v13H8a3 3 0 01-3-3z" /><path d="M5 17a3 3 0 013-3h11" /></>,
  check: <path d="M5 12.5l4 4L19 7" />,
  clock: <><circle cx="12" cy="12" r="8.5" /><path d="M12 7.5V12l3 2" /></>,
  dot: <circle cx="12" cy="12" r="4" fill="currentColor" stroke="none" />,
  x: <path d="M7 7l10 10M17 7L7 17" />,
  pause: <><circle cx="12" cy="12" r="8.5" /><path d="M10 9v6M14 9v6" /></>,
  download: <path d="M12 4v11m0 0l-4.5-4.5M12 15l4.5-4.5M5 19h14" />,
  close: <path d="M6 6l12 12M18 6L6 18" />,
  sheet: <><rect x="4" y="4" width="16" height="16" rx="1.5" /><path d="M4 9.5h16M4 14.5h16M10 4v16" /></>,
  upload: <path d="M12 16V5m0 0L7.5 9.5M12 5l4.5 4.5M5 19h14" />,
  warn: <><path d="M12 4l9 16H3z" /><path d="M12 10v4.5M12 17.2v.3" /></>,
  shield: <><path d="M12 3l7 3v5c0 4.5-3 8.4-7 10-4-1.6-7-5.5-7-10V6z" /><path d="M8.5 12l2.5 2.5 4.5-5" /></>,
};
export function Icon({ name, size = 18, stroke = 1.6 }: { name: keyof typeof ICONS | string; size?: number; stroke?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={stroke} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {ICONS[name]}
    </svg>
  );
}

const STATUS: Record<string, { icon: string; label: string }> = {
  ACCEPTED: { icon: "check", label: "Accepted" },
  SUBMITTED: { icon: "clock", label: "With the FIU" },
  GENERATED: { icon: "dot", label: "Ready to submit" },
  REJECTED: { icon: "x", label: "Rejected" },
  HELD: { icon: "pause", label: "Held" },
  REPORTED: { icon: "check", label: "Reported" },
  AWAITING: { icon: "dot", label: "Ready to submit" },
};
export function Status({ value }: { value: string }) {
  const s = STATUS[value] ?? { icon: "dot", label: value };
  const cls = value === "REPORTED" ? "ACCEPTED" : value === "AWAITING" ? "GENERATED" : value;
  return (
    <span className={`status ${cls}`}>
      <Icon name={s.icon} size={15} stroke={2} />
      {s.label}
    </span>
  );
}

export function Family({ source, long = false }: { source: Source; long?: boolean }) {
  const f = FAMILY[source];
  return (
    <span className="fam">
      <span className="swatch" style={{ background: f.color }} />
      {long ? `${f.label} (${f.short})` : f.short}
    </span>
  );
}

export function Drawer({ title, kicker, onClose, children, actions }: { title: ReactNode; kicker?: ReactNode; onClose: () => void; children: ReactNode; actions?: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const prev = document.activeElement as HTMLElement | null;
    ref.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
      prev?.focus?.();
    };
  }, [onClose]);
  return (
    <>
      <div className="scrim" onClick={onClose} />
      <div className="drawer" role="dialog" aria-modal="true" aria-labelledby="drawer-title" tabIndex={-1} ref={ref}>
        <div className="drawer-head">
          <div style={{ minWidth: 0 }}>
            {kicker && <div style={{ color: "var(--silver)", fontSize: 13.5 }}>{kicker}</div>}
            <h2 id="drawer-title">{title}</h2>
          </div>
          <div style={{ marginLeft: "auto", display: "flex", gap: 10, alignItems: "center" }}>
            {actions}
            <button className="close" onClick={onClose} aria-label="Close panel"><Icon name="close" /></button>
          </div>
        </div>
        <div className="drawer-body">{children}</div>
      </div>
    </>
  );
}

export function Seg<T extends string>({ value, onChange, options, label }: { value: T; onChange: (v: T) => void; options: { value: T; label: ReactNode }[]; label: string }) {
  return (
    <div className="seg" role="group" aria-label={label}>
      {options.map((o) => (
        <button key={o.value} aria-pressed={o.value === value} onClick={() => onChange(o.value)}>{o.label}</button>
      ))}
    </div>
  );
}

export function Figure({ value, unit, label, hint }: { value: ReactNode; unit?: string; label: string; hint?: ReactNode }) {
  return (
    <div className="figure">
      <div className="num">{value}{unit && <small>{unit}</small>}</div>
      <div className="lbl">{label}</div>
      {hint && <div className="hint">{hint}</div>}
    </div>
  );
}

export function Skeleton({ h = 280 }: { h?: number }) {
  return <div className="skeleton" style={{ height: h }} aria-hidden="true" />;
}

export function ErrorNote({ message }: { message: string }) {
  return <div className="callout">The data could not be loaded ({message}). Check that the Kairos Lex service is running, then reload the page.</div>;
}
