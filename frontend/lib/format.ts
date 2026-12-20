/** Shared, locale-stable formatting helpers so dates and labels read the same on every page. */

const DATE = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric" });
const DATE_TIME = new Intl.DateTimeFormat("en-IN", {
  day: "numeric",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});
const SHORT = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short" });

function toDate(v: string | number | Date | null | undefined): Date | null {
  if (v === null || v === undefined || v === "") return null;
  const d = v instanceof Date ? v : new Date(v);
  return Number.isNaN(d.getTime()) ? null : d;
}

export function formatDate(v: string | number | Date | null | undefined, fallback = "—") {
  const d = toDate(v);
  return d ? DATE.format(d) : fallback;
}

export function formatDateTime(v: string | number | Date | null | undefined, fallback = "—") {
  const d = toDate(v);
  return d ? DATE_TIME.format(d) : fallback;
}

export function formatShortDate(v: string | number | Date | null | undefined, fallback = "—") {
  const d = toDate(v);
  return d ? SHORT.format(d) : fallback;
}

/** "just now", "5 min ago", "3 h ago", "2 days ago", then an absolute date. */
export function timeAgo(v: string | number | Date | null | undefined, fallback = "—") {
  const d = toDate(v);
  if (!d) return fallback;
  const s = Math.round((Date.now() - d.getTime()) / 1000);
  if (s < 45) return "just now";
  const m = Math.round(s / 60);
  if (m < 60) return `${m} min ago`;
  const h = Math.round(m / 60);
  if (h < 24) return `${h} h ago`;
  const days = Math.round(h / 24);
  if (days < 7) return `${days} day${days === 1 ? "" : "s"} ago`;
  return DATE.format(d);
}

/** COMPLIANCE_RUN_EXECUTED → "Compliance run executed" */
export function humanize(code: string | null | undefined) {
  if (!code) return "";
  const s = code.replace(/[_-]+/g, " ").trim().toLowerCase();
  return s.charAt(0).toUpperCase() + s.slice(1);
}

export function pct(part: number, total: number, digits = 0) {
  if (!total) return "0%";
  return `${((part / total) * 100).toFixed(digits)}%`;
}

export function formatNumber(n: number | null | undefined, digits = 0) {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  return n.toLocaleString("en-IN", { maximumFractionDigits: digits, minimumFractionDigits: digits });
}

export function formatBytes(bytes: number | null | undefined) {
  if (!bytes && bytes !== 0) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}
