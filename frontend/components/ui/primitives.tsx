import React from "react";
import { cn } from "@/lib/utils";

export function Button({
  className,
  variant = "primary",
  size = "md",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost" | "danger" | "outline";
  size?: "sm" | "md" | "lg";
}) {
  const variants = {
    primary:
      "bg-bw-indigo hover:bg-indigo-500 text-white shadow-sm border border-indigo-400/20",
    secondary:
      "bg-bw-card hover:bg-slate-800 text-bw-text border border-bw-border",
    outline:
      "bg-transparent hover:bg-bw-card text-bw-text border border-bw-border",
    ghost: "bg-transparent hover:bg-white/5 text-bw-secondary hover:text-bw-text",
    danger:
      "bg-rose-600/90 hover:bg-rose-500 text-white border border-rose-500/30",
  };
  const sizes = {
    sm: "px-3 py-1.5 text-xs rounded-lg",
    md: "px-4 py-2 text-sm rounded-lg",
    lg: "px-5 py-2.5 text-sm rounded-xl",
  };
  return (
    <button
      className={cn(
        "inline-flex items-center justify-center gap-2 font-medium transition-all disabled:opacity-50 disabled:cursor-not-allowed focus:outline-none focus:ring-2 focus:ring-bw-indigo/60",
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    />
  );
}

export function Card({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "bg-bw-card/95 border border-bw-border rounded-2xl shadow-card",
        className
      )}
      {...props}
    />
  );
}

export function Badge({
  className,
  ...props
}: React.HTMLAttributes<HTMLSpanElement>) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 px-2.5 py-0.5 text-xs font-medium rounded-full border border-bw-border bg-bw-surface text-bw-secondary",
        className
      )}
      {...props}
    />
  );
}

export function Input({
  className,
  ...props
}: React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={cn(
        "w-full rounded-lg bg-bw-surface border border-bw-border px-3.5 py-2 text-sm text-bw-text placeholder:text-bw-muted focus:outline-none focus:ring-2 focus:ring-bw-indigo/60 focus:border-bw-indigo",
        className
      )}
      {...props}
    />
  );
}

export function Textarea({
  className,
  ...props
}: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <textarea
      className={cn(
        "w-full rounded-lg bg-bw-surface border border-bw-border px-3.5 py-2.5 text-sm text-bw-text placeholder:text-bw-muted focus:outline-none focus:ring-2 focus:ring-bw-indigo/60 focus:border-bw-indigo",
        className
      )}
      {...props}
    />
  );
}

export function Select({
  className,
  ...props
}: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      className={cn(
        "w-full rounded-lg bg-bw-surface border border-bw-border px-3 py-2 text-sm text-bw-text focus:outline-none focus:ring-2 focus:ring-bw-indigo/60 focus:border-bw-indigo",
        className
      )}
      {...props}
    />
  );
}

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-6 border-b border-bw-border/70">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-bw-text">{title}</h1>
        {subtitle && <p className="text-sm text-bw-secondary mt-1">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <Card className="p-10 text-center flex flex-col items-center justify-center gap-3 border-dashed">
      <div className="w-11 h-11 rounded-xl bg-bw-indigo/15 text-bw-indigo flex items-center justify-center">
        {icon}
      </div>
      <h3 className="text-base font-medium text-bw-text">{title}</h3>
      <p className="text-sm text-bw-secondary max-w-md">{description}</p>
      {action && <div className="mt-2">{action}</div>}
    </Card>
  );
}
