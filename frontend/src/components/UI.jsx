import { forwardRef, useEffect, useRef } from "react";
import { AlertCircle, Loader2 } from "lucide-react";

export const STATUS = {
  weak: { label: "Weak", text: "text-weak", bg: "bg-weak-tint", bar: "bg-weak-bar", rail: "border-l-weak-bar", hex: "#D64545" },
  medium: { label: "Medium", text: "text-medium", bg: "bg-medium-tint", bar: "bg-medium-bar", rail: "border-l-medium-bar", hex: "#E0A800" },
  strong: { label: "Strong", text: "text-strong", bg: "bg-strong-tint", bar: "bg-strong-bar", rail: "border-l-strong-bar", hex: "#2E9E6B" },
  unattempted: { label: "Not attempted", text: "text-idle", bg: "bg-idle-tint", bar: "bg-idle-bar", rail: "border-l-idle-bar", hex: "#9AA7AF" },
};

export function StatusBadge({ status }) {
  const s = STATUS[status] || STATUS.unattempted;
  return <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ${s.bg} ${s.text}`}>
    <span className={`h-1.5 w-1.5 rounded-full ${s.bar}`} />{s.label}</span>;
}

export const Button = forwardRef(function Button({ variant = "primary", loading, className = "", children, ...rest }, ref) {
  const base = "inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-50";
  const styles = {
    primary: "bg-accent text-white hover:bg-accent-dark",
    secondary: "border border-line bg-white text-ink hover:bg-paper",
    danger: "bg-weak text-white hover:bg-weak/90",
    ghost: "text-ink-soft hover:bg-ink/5",
  };
  return (
    <button ref={ref} className={`${base} ${styles[variant]} ${className}`} {...rest} disabled={loading || rest.disabled}>
      {loading && <Loader2 className="h-4 w-4 animate-spin" />}{children}
    </button>
  );
});

export function Spinner({ label = "Loading" }) {
  return <div className="flex items-center justify-center gap-2 py-16 text-ink-mute" role="status">
    <Loader2 className="h-5 w-5 animate-spin" /><span className="text-sm">{label}...</span></div>;
}

export function ErrorBanner({ message, onRetry }) {
  if (!message) return null;
  return <div role="alert" className="flex items-start gap-3 rounded-lg border border-weak/30 bg-weak-tint p-3 text-sm text-weak">
    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" /><p className="flex-1">{message}</p>
    {onRetry && <button onClick={onRetry} className="font-semibold underline">Retry</button>}</div>;
}

export function EmptyState({ icon: Icon, title, text, action }) {
  return <div className="card flex flex-col items-center px-6 py-14 text-center">
    {Icon && <div className="mb-4 rounded-full bg-accent-tint p-3 text-accent"><Icon className="h-6 w-6" /></div>}
    <h3 className="text-lg font-semibold">{title}</h3>
    <p className="mt-1 max-w-md text-sm text-ink-mute">{text}</p>
    {action && <div className="mt-5">{action}</div>}</div>;
}

export function PageHeader({ title, subtitle, actions }) {
  return <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
    <div><h1 className="text-3xl font-medium tracking-tight">{title}</h1>
      {subtitle && <p className="mt-1 max-w-2xl text-sm text-ink-mute">{subtitle}</p>}</div>
    {actions && <div className="flex gap-2">{actions}</div>}</div>;
}

export function Stat({ label, value, hint, icon: Icon }) {
  return <div className="card p-4">
    <div className="flex items-center justify-between text-ink-mute"><span className="text-sm">{label}</span>{Icon && <Icon className="h-4 w-4" />}</div>
    <div className="mt-2 font-serif text-3xl">{value}</div>
    {hint && <div className="mt-1 text-xs text-ink-mute">{hint}</div>}</div>;
}

export function ConfirmDialog({ open, title, text, confirmLabel = "Confirm", danger, onConfirm, onCancel, busy }) {
  const ref = useRef(null);
  useEffect(() => {
    if (!open) return;
    const onKey = (e) => e.key === "Escape" && onCancel();
    window.addEventListener("keydown", onKey);
    ref.current?.focus();
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onCancel]);
  if (!open) return null;
  return <div className="fixed inset-0 z-40 flex items-center justify-center bg-ink/50 p-4" onClick={onCancel}>
    <div role="alertdialog" aria-modal="true" aria-labelledby="cd-title" className="card w-full max-w-md p-6 shadow-xl" onClick={(e) => e.stopPropagation()}>
      <h2 id="cd-title" className="text-xl font-medium">{title}</h2>
      <p className="mt-2 text-sm text-ink-mute">{text}</p>
      <div className="mt-6 flex justify-end gap-2">
        <Button ref={ref} variant="secondary" onClick={onCancel}>Cancel</Button>
        <Button variant={danger ? "danger" : "primary"} onClick={onConfirm} loading={busy}>{confirmLabel}</Button>
      </div></div></div>;
}

export function DemoNotice({ text }) {
  if (!text) return null;
  return <div className="rounded-lg border border-medium/30 bg-medium-tint px-3 py-2 text-sm text-medium">{text}</div>;
}

export const fmtDate = (iso) => iso ? new Date(/Z|[+-]\d\d:\d\d$/.test(iso) ? iso : iso + "Z").toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : "";
export const typeLabel = { syllabus: "Syllabus", study_material: "Study material", past_paper: "Past paper" };
