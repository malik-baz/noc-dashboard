"use client";
import Link from "next/link";
import { Activity, ArrowUpRight, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { number, time, type Event, type Incident } from "@/lib/noc";

export function Status({ value }: { value: string }) {
  const color = ["up", "healthy", "resolved", "running"].includes(value)
    ? "border-emerald-400/20 bg-emerald-400/10 text-emerald-300"
    : ["down", "critical"].includes(value)
      ? "border-red-400/20 bg-red-400/10 text-red-300"
      : ["degraded", "warning", "major", "active"].includes(value)
        ? "border-amber-400/20 bg-amber-400/10 text-amber-300"
        : "border-slate-400/20 bg-slate-400/10 text-slate-300";
  return (
    <Badge className={`${color} whitespace-nowrap capitalize`}>
      <span className="size-1.5 rounded-full bg-current" />
      {value.replaceAll("_", " ")}
    </Badge>
  );
}
export function PageTitle({
  title,
  description,
  updated,
  refresh,
}: {
  title: string;
  description: string;
  updated?: Date;
  refresh?: () => void;
}) {
  return (
    <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
      <div>
        <p className="mb-2 text-[10px] font-semibold tracking-[.2em] text-primary">
          NETWORK OPERATIONS
        </p>
        <h1 className="text-2xl font-semibold tracking-tight lg:text-3xl">
          {title}
        </h1>
        <p className="mt-2 text-sm text-muted-foreground">{description}</p>
      </div>
      {refresh && (
        <div className="flex items-center gap-3">
          <span className="text-xs text-muted-foreground">
            {updated
              ? `Updated ${updated.toLocaleTimeString()}`
              : "Connecting…"}
          </span>
          <Button variant="outline" size="sm" onClick={refresh}>
            <RefreshCw className="size-3.5" />
            Refresh
          </Button>
        </div>
      )}
    </div>
  );
}
export function Notice({
  error,
  loading,
  retry,
}: {
  error?: string;
  loading: boolean;
  retry?: () => void;
}) {
  if (error)
    return (
      <div
        role="alert"
        className="mb-5 flex flex-wrap items-center gap-4 rounded-lg border border-red-400/30 bg-red-400/5 p-5 text-sm text-red-200"
      >
        {error}{" "}
        {retry && (
          <Button variant="outline" size="sm" onClick={retry}>
            Retry
          </Button>
        )}
      </div>
    );
  if (loading)
    return (
      <div
        role="status"
        className="my-6 rounded-lg border bg-card p-8 text-sm text-muted-foreground"
      >
        <Activity className="mr-2 inline size-4 animate-pulse" />
        Loading network observations…
      </div>
    );
  return null;
}
export function Panel({
  title,
  children,
  href,
  className = "",
}: {
  title: string;
  children: React.ReactNode;
  href?: string;
  className?: string;
}) {
  return (
    <section
      className={`min-w-0 overflow-hidden rounded-xl border bg-card ${className}`}
    >
      <div className="flex items-center justify-between gap-2 border-b px-5 py-4">
        <h2 className="text-sm font-semibold">{title}</h2>
        {href && (
          <Link
            href={href}
            className="flex items-center gap-1 text-xs text-primary"
          >
            View all
            <ArrowUpRight className="size-3" />
          </Link>
        )}
      </div>
      {children}
    </section>
  );
}
export function Stat({
  label,
  value,
  hint,
  tone = "",
}: {
  label: string;
  value: string | number;
  hint?: string;
  tone?: string;
}) {
  return (
    <div className="rounded-xl border bg-card p-5">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className={`mt-3 text-2xl font-semibold tabular-nums ${tone}`}>
        {value}
      </p>
      {hint && <p className="mt-2 text-xs text-muted-foreground">{hint}</p>}
    </div>
  );
}
export function Health({ value }: { value: number | null }) {
  return (
    <div className="flex min-w-24 items-center gap-3">
      <div className="h-1.5 flex-1 overflow-hidden rounded bg-muted">
        <div
          className={`h-full rounded ${value != null && value >= 85 ? "bg-emerald-400" : value != null && value >= 50 ? "bg-amber-400" : "bg-red-400"}`}
          style={{ width: `${value ?? 0}%` }}
        />
      </div>
      <span className="text-xs tabular-nums">{number(value, "%", 0)}</span>
    </div>
  );
}
export function Empty({
  children = "No records match this view.",
}: {
  children?: React.ReactNode;
}) {
  return (
    <p className="p-8 text-center text-sm text-muted-foreground">{children}</p>
  );
}
export function Select({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  options: [string, string][];
}) {
  return (
    <label className="flex min-w-32 flex-col gap-1.5 text-xs text-muted-foreground">
      {label}
      <select
        className="noc-input"
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        {options.map(([v, text]) => (
          <option key={v} value={v}>
            {text}
          </option>
        ))}
      </select>
    </label>
  );
}
export function Pager({
  total,
  offset,
  limit = 20,
  setOffset,
}: {
  total: number;
  offset: number;
  limit?: number;
  setOffset: (n: number) => void;
}) {
  return (
    <div className="flex items-center justify-between gap-3 border-t p-4 text-xs text-muted-foreground">
      <span>
        {total
          ? `${offset + 1}–${Math.min(offset + limit, total)} of ${total}`
          : "0 results"}
      </span>
      <div className="flex gap-2">
        <Button
          size="sm"
          variant="outline"
          disabled={offset === 0}
          onClick={() => setOffset(Math.max(0, offset - limit))}
        >
          Previous
        </Button>
        <Button
          size="sm"
          variant="outline"
          disabled={offset + limit >= total}
          onClick={() => setOffset(offset + limit)}
        >
          Next
        </Button>
      </div>
    </div>
  );
}
export function Events({ items }: { items: Event[] }) {
  return items.length ? (
    <ol className="divide-y">
      {items.map((e) => (
        <li key={e.id} className="flex gap-3 px-5 py-4">
          <span
            className={`mt-1.5 size-1.5 shrink-0 rounded-full ${e.severity === "critical" ? "bg-red-400" : e.severity === "major" || e.severity === "warning" ? "bg-amber-400" : "bg-primary"}`}
          />
          <div className="min-w-0">
            <p className="text-sm leading-6">{e.message}</p>
            <p className="mt-1 text-xs text-muted-foreground">
              {time(e.occurred_at)}
              {e.device_id && (
                <>
                  {" "}
                  ·{" "}
                  <Link
                    className="text-primary"
                    href={`/devices/${e.device_id}`}
                  >
                    {e.device_name || `Device ${e.device_id}`}
                  </Link>
                </>
              )}
            </p>
          </div>
        </li>
      ))}
    </ol>
  ) : (
    <Empty>No events in the selected period.</Empty>
  );
}
export function Incidents({ items }: { items: Incident[] }) {
  return items.length ? (
    <div className="divide-y">
      {items.map((i) => (
        <details key={i.id} className="group px-5 py-4">
          <summary className="cursor-pointer text-sm">
            <span className="mr-2 text-muted-foreground">
              INC-{String(i.id).padStart(4, "0")}
            </span>
            {i.title}
            <span className="ml-2 inline-block">
              <Status value={i.status} />
            </span>
          </summary>
          <div className="mt-3 space-y-2 text-xs leading-5 text-muted-foreground">
            <p>
              {time(i.started_at)} → {i.ended_at ? time(i.ended_at) : "Ongoing"}{" "}
              · {i.severity}
            </p>
            <p>{i.probable_cause || "Cause not recorded"}</p>
            <p>{i.impact}</p>
            <p>{i.resolution}</p>
            <Link className="text-primary" href={`/devices/${i.device_id}`}>
              Open affected device →
            </Link>
          </div>
        </details>
      ))}
    </div>
  ) : (
    <Empty>No incidents recorded.</Empty>
  );
}
