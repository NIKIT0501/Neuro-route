import { createContext, useCallback, useContext, useEffect, useId, useRef, useState, type ButtonHTMLAttributes, type CSSProperties, type ReactNode } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { AlertTriangle, CheckCircle2, Info, Loader2, X, XCircle } from "lucide-react";
import { ApiError } from "../../api/client";
import "./ui.css";

export const cx = (...a: (string | false | null | undefined)[]) => a.filter(Boolean).join(" ");

export function Button({ variant, size, icon, loading, children, className, ...rest }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "ghost"; size?: "sm" | "lg"; icon?: ReactNode; loading?: boolean }) {
  return <button {...rest} disabled={rest.disabled || loading} className={cx("btn", variant, size, !children && "icon", className)}>{loading ? <Loader2 size={15} className="spin" /> : icon}{children}</button>;
}

export function Card({ title, sub, actions, children, flush, className, hover, style }: { title?: ReactNode; sub?: ReactNode; actions?: ReactNode; children?: ReactNode; flush?: boolean; className?: string; hover?: boolean; style?: CSSProperties }) {
  return (
    <section className={cx("card", hover && "hover", className)} style={style}>
      {(title || actions) && <div className="card-head"><div><h2>{title}</h2>{sub && <div className="card-sub">{sub}</div>}</div>{actions && <div className="row">{actions}</div>}</div>}
      <div className={cx("card-body", flush && "flush")}>{children}</div>
    </section>
  );
}

export type Tone = "ok" | "warn" | "bad" | "blue" | "violet" | "aqua" | "";
export const Badge = ({ tone = "", dot, children }: { tone?: Tone; dot?: boolean; children: ReactNode }) => <span className={cx("badge", tone)}>{dot && <i className="dot" />}{children}</span>;
export const sevTone = (s?: string | null): Tone => s === "CRITICAL" || s === "HIGH" ? "bad" : s === "MEDIUM" ? "warn" : s === "LOW" ? "ok" : "";
export const levelTone = (l?: string | null): Tone => l === "high" ? "ok" : l === "medium" ? "warn" : l === "low" ? "bad" : "";
export const SeverityBadge = ({ s }: { s?: string | null }) => s ? <Badge tone={sevTone(s)} dot>{s.charAt(0) + s.slice(1).toLowerCase()}</Badge> : null;

export const Skeleton = ({ h = 16, w = "100%", style }: { h?: number; w?: number | string; style?: CSSProperties }) => <div className="skeleton" style={{ height: h, width: w, ...style }} />;
export const CardSkeleton = ({ rows = 4 }: { rows?: number }) => <div className="card"><div className="card-body col"><Skeleton h={14} w="40%" />{Array.from({ length: rows }).map((_, i) => <Skeleton key={i} h={i === 0 ? 38 : 12} w={i === 0 ? "55%" : `${90 - i * 12}%`} />)}</div></div>;

export function Callout({ tone = "", icon, children }: { tone?: Tone; icon?: ReactNode; children: ReactNode }) {
  const I = tone === "bad" ? XCircle : tone === "warn" ? AlertTriangle : tone === "ok" ? CheckCircle2 : Info;
  return <div className={cx("callout", tone)}>{icon ?? <I size={16} />}<div className="grow">{children}</div></div>;
}

export function ErrorBlock({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  const e = error instanceof ApiError ? error : null;
  return (
    <div className="card"><div className="card-body col" style={{ alignItems: "flex-start" }}>
      <Callout tone="bad"><strong>{e?.status === 0 ? "API unreachable" : "Something went wrong"}</strong><div>{error.message}</div>{e?.issues?.length ? <ul style={{ margin: "6px 0 0", paddingLeft: 18 }}>{e.issues.slice(0, 5).map((i, k) => <li key={k}>{i}</li>)}</ul> : null}</Callout>
      {onRetry && <Button size="sm" onClick={onRetry}>Try again</Button>}
    </div></div>
  );
}

export function EmptyState({ art, title, text, action }: { art?: ReactNode; title: string; text: string; action?: ReactNode }) {
  return (
    <div className="empty">{art && <div className="empty-art">{art}</div>}<h3>{title}</h3><p className="muted">{text}</p>{action && <div style={{ marginTop: 14 }}>{action}</div>}</div>
  );
}

export function Segmented<V extends string>({ value, options, onChange }: { value: V; options: { value: V; label: ReactNode }[]; onChange: (v: V) => void }) {
  return <div className="seg" role="tablist">{options.map((o) => <button key={o.value} role="tab" aria-selected={o.value === value} className={o.value === value ? "on" : ""} onClick={() => onChange(o.value)}>{o.label}</button>)}</div>;
}
export const Switch = ({ on, onChange, label }: { on: boolean; onChange: (v: boolean) => void; label: string }) => <button role="switch" aria-checked={on} aria-label={label} className={cx("switch", on && "on")} onClick={() => onChange(!on)} />;

export function Field({ label, error, hint, children }: { label: string; error?: string | null; hint?: string; children: ReactNode }) {
  return <div className="field"><label><span>{label}</span>{children}</label>{error ? <div className="field-error">{error}</div> : hint ? <div className="tiny muted">{hint}</div> : null}</div>;
}

export function Select({ value, options, onChange, ...rest }: { value: string; options: { value: string; label: string }[]; onChange: (v: string) => void; "aria-label"?: string; style?: CSSProperties }) {
  return <select className="select" value={value} onChange={(e) => onChange(e.target.value)} {...rest}>{options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select>;
}

export function Tabs<V extends string>({ value, tabs, onChange }: { value: V; tabs: { value: V; label: string }[]; onChange: (v: V) => void }) {
  return <div className="tabs" role="tablist">{tabs.map((t) => <button key={t.value} role="tab" aria-selected={t.value === value} className={t.value === value ? "on" : ""} onClick={() => onChange(t.value)}>{t.label}</button>)}</div>;
}

export function Slider({ value, min, max, step, onChange, label }: { value: number; min: number; max: number; step?: number; onChange: (v: number) => void; label: string }) {
  const p = max > min ? ((value - min) / (max - min)) * 100 : 0;
  return <input type="range" className="range" aria-label={label} min={min} max={max} step={step ?? (max - min) / 200} value={value} style={{ "--p": `${p}%` } as CSSProperties} onChange={(e) => onChange(+e.target.value)} />;
}

export function Stat({ label, value, unit, hint, tone, icon, spark }: { label: string; value: ReactNode; unit?: string; hint?: ReactNode; tone?: Tone; icon?: ReactNode; spark?: ReactNode }) {
  return (
    <div className="stat card hover">
      <div className="row between"><span className="eyebrow">{label}</span>{icon && <span className={cx("stat-ico", tone)}>{icon}</span>}</div>
      <div className="stat-val num">{value}{unit && <small>{unit}</small>}</div>
      <div className="row between"><span className="small muted">{hint}</span>{spark}</div>
    </div>
  );
}

export function Modal({ open, onClose, title, children, footer, width = 520 }: { open: boolean; onClose: () => void; title: string; children: ReactNode; footer?: ReactNode; width?: number }) {
  useEffect(() => { if (!open) return; const k = (e: KeyboardEvent) => e.key === "Escape" && onClose(); window.addEventListener("keydown", k); return () => window.removeEventListener("keydown", k); }, [open, onClose]);
  return (
    <AnimatePresence>{open && (
      <motion.div className="scrim" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onMouseDown={onClose}>
        <motion.div role="dialog" aria-modal="true" aria-label={title} className="modal card" style={{ width }} initial={{ opacity: 0, y: 16, scale: .98 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: 8 }} transition={{ duration: .2 }} onMouseDown={(e) => e.stopPropagation()}>
          <div className="card-head"><h2>{title}</h2><Button variant="ghost" size="sm" aria-label="Close" onClick={onClose} icon={<X size={16} />} /></div>
          <div className="card-body">{children}</div>
          {footer && <div className="modal-foot">{footer}</div>}
        </motion.div>
      </motion.div>
    )}</AnimatePresence>
  );
}

/** Small hover tooltip. */
export function Tip({ text, children }: { text: ReactNode; children: ReactNode }) {
  const [pos, setPos] = useState<{ x: number; y: number } | null>(null);
  return (
    <span style={{ display: "inline-flex" }} onMouseMove={(e) => setPos({ x: e.clientX + 12, y: e.clientY + 14 })} onMouseLeave={() => setPos(null)} onFocus={(e) => { const r = e.currentTarget.getBoundingClientRect(); setPos({ x: r.left, y: r.bottom + 6 }); }} onBlur={() => setPos(null)}>
      {children}{pos && <div className="tip" style={{ left: Math.min(pos.x, window.innerWidth - 280), top: pos.y }} role="tooltip">{text}</div>}
    </span>
  );
}

/* toasts */
type ToastKind = "ok" | "bad" | "info";
const ToastCtx = createContext<(kind: ToastKind, text: string) => void>(() => {});
export const useToast = () => useContext(ToastCtx);
export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<{ id: number; kind: ToastKind; text: string }[]>([]);
  const n = useRef(0);
  const push = useCallback((kind: ToastKind, text: string) => { const id = ++n.current; setItems((a) => [...a, { id, kind, text }]); setTimeout(() => setItems((a) => a.filter((x) => x.id !== id)), 4200); }, []);
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="toasts" aria-live="polite"><AnimatePresence>{items.map((t) => (
        <motion.div key={t.id} layout initial={{ opacity: 0, x: 24 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: 24 }} className={cx("toast card", t.kind)}>
          {t.kind === "ok" ? <CheckCircle2 size={16} /> : t.kind === "bad" ? <XCircle size={16} /> : <Info size={16} />}<span>{t.text}</span>
        </motion.div>
      ))}</AnimatePresence></div>
    </ToastCtx.Provider>
  );
}

export function Accordion({ title, children, defaultOpen }: { title: ReactNode; children: ReactNode; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(!!defaultOpen);
  return (
    <div className="acc">
      <button className="acc-btn" aria-expanded={open} onClick={() => setOpen(!open)}><span>{title}</span><motion.span animate={{ rotate: open ? 45 : 0 }} transition={{ duration: .18 }}>+</motion.span></button>
      <AnimatePresence initial={false}>{open && <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: .22 }} style={{ overflow: "hidden" }}><div className="acc-body">{children}</div></motion.div>}</AnimatePresence>
    </div>
  );
}

export const PageHead = ({ eyebrow, title, text, actions }: { eyebrow?: string; title: string; text?: string; actions?: ReactNode }) => (
  <div className="page-head"><div>{eyebrow && <div className="eyebrow" style={{ marginBottom: 6 }}>{eyebrow}</div>}<h1>{title}</h1>{text && <p>{text}</p>}</div>{actions && <div className="row wrap">{actions}</div>}</div>
);

export const Bullets = ({ items }: { items: string[] }) => items.length ? <ul className="bullets">{items.map((x, i) => <li key={i}>{x}</li>)}</ul> : <span className="muted small">None.</span>;
