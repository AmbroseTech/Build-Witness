import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatDate(value?: string | null): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}

export function formatDateTime(value?: string | null): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function statusTone(status: string): string {
  const s = (status || "").toLowerCase();
  if (["approved", "published", "active", "launched", "completed", "connected"].includes(s)) {
    return "bg-emerald-500/15 text-emerald-300 border-emerald-500/30";
  }
  if (["scheduled", "in_development", "in_review", "testing", "planning", "discovered"].includes(s)) {
    return "bg-sky-500/15 text-sky-300 border-sky-500/30";
  }
  if (["failed", "rejected", "error", "revoked"].includes(s)) {
    return "bg-rose-500/15 text-rose-300 border-rose-500/30";
  }
  if (["warning", "retrying", "pending", "idea", "draft"].includes(s)) {
    return "bg-amber-500/15 text-amber-300 border-amber-500/30";
  }
  return "bg-slate-500/15 text-slate-300 border-slate-500/30";
}
