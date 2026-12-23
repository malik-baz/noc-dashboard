"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  Activity,
  ArrowDown,
  ArrowRight,
  ArrowUpRight,
  Check,
  CheckCircle2,
  CircleDashed,
  Clock3,
  Database,
  FileCheck2,
  HardDrive,
  Info,
  Layers3,
  LoaderCircle,
  RefreshCw,
  Server,
  ShieldCheck,
  TriangleAlert,
} from "lucide-react";
import {
  readinessSchema,
  type ReadinessReport,
  type ServiceKey,
} from "@/lib/health";
import { cn } from "@/lib/utils";
import { SimulationStatus } from "@/components/simulation-status";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

const serviceInfo = [
  { key: "api", name: "API service", subtitle: "FastAPI", icon: Server },
  { key: "postgres", name: "Database", subtitle: "PostgreSQL", icon: Database },
  { key: "redis", name: "Cache service", subtitle: "Redis", icon: Layers3 },
  {
    key: "pgvector",
    name: "Vector engine",
    subtitle: "pgvector",
    icon: HardDrive,
  },
] satisfies {
  key: ServiceKey;
  name: string;
  subtitle: string;
  icon: typeof Server;
}[];

function HealthIndicator({ state, label }: { state?: string; label?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-2 text-sm font-medium",
        state === "healthy"
          ? "text-emerald-400"
          : state === "unhealthy"
            ? "text-amber-400"
            : "text-muted-foreground",
      )}
    >
      <span
        className={cn(
          "size-1.5 rounded-full",
          state === "healthy"
            ? "bg-emerald-400"
            : state === "unhealthy"
              ? "bg-amber-400"
              : "bg-slate-500",
        )}
      />
      {label ??
        (state === "healthy"
          ? "Operational"
          : state === "unhealthy"
            ? "Unavailable"
            : "Not checked")}
    </span>
  );
}

export function PlatformDashboard({
  systemOnly = false,
}: {
  systemOnly?: boolean;
}) {
  const [report, setReport] = useState<ReadinessReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(true);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function load() {
      setBusy(true);
      try {
        const response = await fetch("/api/health", {
          cache: "no-store",
          signal: AbortSignal.any([
            controller.signal,
            AbortSignal.timeout(12_000),
          ]),
        });
        if (response.status !== 200 && response.status !== 503)
          throw new Error("Unavailable");
        const next = readinessSchema.parse(await response.json());
        if (!controller.signal.aborted) {
          setReport(next);
          setError(null);
        }
      } catch {
        if (!controller.signal.aborted) {
          setReport(null);
          setError(
            "The API could not be reached. Check the backend service, then retry.",
          );
        }
      } finally {
        if (!controller.signal.aborted) {
          setBusy(false);
          timer = setTimeout(load, 15_000);
        }
      }
    }
    void load();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [refreshKey]);

  const ready = report?.status === "ready";
  const count = report
    ? Object.values(report.checks).filter((c) => c.status === "healthy").length
    : 0;
  const headline = report
    ? ready
      ? "Platform ready"
      : "Platform needs attention"
    : busy
      ? "Checking platform…"
      : "API connection unavailable";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="mb-2 flex items-center gap-2 text-xs font-medium tracking-wider text-muted-foreground">
            <span className="h-px w-5 bg-primary" />
            OPERATIONS WORKSPACE
          </div>
          <h1 className="text-2xl font-semibold tracking-tight lg:text-[28px]">
            {systemOnly ? "System status" : "NOC Overview"}
          </h1>
          <p className="mt-2 text-sm text-muted-foreground">
            {systemOnly
              ? "Dependency health and platform readiness."
              : "Your network operations workspace. Built for a synthetic environment."}
          </p>
        </div>
        <Button
          variant="outline"
          onClick={() => setRefreshKey((v) => v + 1)}
          disabled={busy}
        >
          <RefreshCw className={cn(busy && "animate-spin")} />
          {busy ? "Checking…" : "Refresh status"}
        </Button>
      </div>

      {error && (
        <div
          role="alert"
          className="flex flex-wrap items-center gap-3 rounded-lg border border-amber-500/30 bg-amber-500/5 px-4 py-3 text-sm text-amber-200"
        >
          <TriangleAlert className="size-5 shrink-0" />
          <span className="flex-1">{error}</span>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setRefreshKey((v) => v + 1)}
            disabled={busy}
          >
            Retry connection
          </Button>
        </div>
      )}

      <section
        aria-label="Platform summary"
        className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-border bg-card px-5 py-4"
      >
        <div className="flex items-center gap-3">
          <span
            className={cn(
              "flex size-10 items-center justify-center rounded-full",
              ready
                ? "bg-emerald-400/10 text-emerald-400"
                : report || error
                  ? "bg-amber-400/10 text-amber-400"
                  : "bg-muted text-muted-foreground",
            )}
          >
            {busy && !report ? (
              <LoaderCircle className="size-5 animate-spin" />
            ) : ready ? (
              <CheckCircle2 className="size-5" />
            ) : (
              <CircleDashed className="size-5" />
            )}
          </span>
          <div>
            <p className="font-medium" role="status">
              {headline}
            </p>
            <p className="mt-1 text-sm text-muted-foreground">
              {report
                ? `${count} of 5 service checks passing`
                : "Waiting for a verified health response"}
              <span className="mx-2 text-border">|</span>Local development
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <Clock3 className="size-3.5" />
          {report
            ? `Checked ${new Date(report.checked_at).toLocaleTimeString("en-GB", { timeZone: "UTC" })} UTC`
            : "No successful check yet"}
          <span className="mx-1 text-border">/</span>15s refresh
        </div>
      </section>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {serviceInfo.map((service) => {
          const check = report?.checks[service.key];
          return (
            <Card key={service.key} aria-label={service.name}>
              <CardHeader className="pb-3">
                <div>
                  <p className="text-sm text-muted-foreground">
                    {service.name}
                  </p>
                  <p className="mt-1 text-lg font-semibold">
                    {service.subtitle}
                  </p>
                </div>
                <span className="rounded-md border border-border bg-muted/50 p-2">
                  <service.icon className="size-[18px] text-muted-foreground" />
                </span>
              </CardHeader>
              <CardContent>
                <div className="flex items-center justify-between gap-2">
                  <HealthIndicator
                    state={check?.status}
                    label={!check && busy ? "Checking" : undefined}
                  />
                  <span className="font-mono text-xs text-muted-foreground">
                    {check?.latency_ms != null
                      ? `${check.latency_ms.toFixed(1)} ms`
                      : "—"}
                  </span>
                </div>
              </CardContent>
            </Card>
          );
        })}
      </div>

      {!systemOnly && (
        <div className="grid gap-5 xl:grid-cols-[minmax(0,1.8fr)_minmax(300px,1fr)]">
          <SimulationStatus />
          <Card>
            <CardHeader className="border-b border-border">
              <div>
                <CardTitle>Environment</CardTitle>
                <p className="mt-1 text-sm text-muted-foreground">
                  Local lab configuration
                </p>
              </div>
              <FlaskIcon />
            </CardHeader>
            <CardContent className="pt-2">
              <dl className="divide-y divide-border text-sm">
                {[
                  ["Data source", "Synthetic only"],
                  ["Release", "0.7.0 · Minimal AI + RAG demo"],
                  ["Network collector", "SyntheticSimulator"],
                  ["User accounts", "Not enabled"],
                  ["AI connection", "Not configured"],
                ].map(([label, value]) => (
                  <div
                    key={label}
                    className="flex justify-between gap-3 py-3.5"
                  >
                    <dt className="text-muted-foreground">{label}</dt>
                    <dd
                      className={cn(
                        "text-right",
                        label === "Data source" && "text-primary",
                      )}
                    >
                      {value}
                    </dd>
                  </div>
                ))}
              </dl>
              <div className="mt-4 flex gap-2.5 rounded-md border border-primary/15 bg-primary/5 p-3 text-sm leading-5 text-muted-foreground">
                <Info className="mt-0.5 size-4 shrink-0 text-primary" />
                <p>
                  No device credentials or external infrastructure are required.
                </p>
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      <Card id="service-health">
        <CardHeader>
          <div>
            <CardTitle>Service health</CardTitle>
            <p className="mt-1 text-sm text-muted-foreground">
              Verified directly against the running services
            </p>
          </div>
          {!systemOnly && (
            <Link
              href="/system"
              className="flex items-center gap-1 text-sm text-primary hover:underline"
            >
              View system
              <ArrowUpRight className="size-4" />
            </Link>
          )}
        </CardHeader>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[540px] text-left text-sm">
            <caption className="sr-only">
              Current platform dependency checks
            </caption>
            <thead className="border-y border-border bg-background/50 text-xs uppercase tracking-wider text-muted-foreground">
              <tr>
                <th scope="col" className="px-5 py-3 font-medium">
                  Component
                </th>
                <th scope="col" className="px-5 py-3 font-medium">
                  Status
                </th>
                <th scope="col" className="px-5 py-3 font-medium">
                  Details
                </th>
                <th scope="col" className="px-5 py-3 text-right font-medium">
                  Response
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {[
                ...serviceInfo,
                {
                  key: "schema" as const,
                  name: "Database migrations",
                  subtitle: "Alembic",
                  icon: FileCheck2,
                },
              ].map((service) => {
                const check = report?.checks[service.key];
                return (
                  <tr key={service.key} className="hover:bg-muted/30">
                    <th scope="row" className="px-5 py-3.5 font-medium">
                      <span className="flex items-center gap-2.5">
                        <service.icon className="size-4 text-muted-foreground" />
                        {service.subtitle}
                      </span>
                    </th>
                    <td className="px-5 py-3.5">
                      <HealthIndicator
                        state={check?.status}
                        label={!check && busy ? "Checking" : undefined}
                      />
                    </td>
                    <td className="px-5 py-3.5 text-muted-foreground">
                      {check?.detail ?? "No current result"}
                    </td>
                    <td className="px-5 py-3.5 text-right font-mono text-xs text-muted-foreground">
                      {check?.latency_ms != null
                        ? `${check.latency_ms.toFixed(1)} ms`
                        : "—"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <div className="flex items-center gap-2 px-5 py-3 text-xs text-muted-foreground">
          <Activity className="size-3.5" />
          Service health refreshes every 15 seconds. Synthetic observations
          advance on simulator ticks and update the NOC views through SSE.
        </div>
      </Card>

      {systemOnly ? (
        <Card>
          <CardHeader>
            <CardTitle>Local service path</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex flex-col items-center justify-center gap-4 rounded-md border border-border bg-background p-6 sm:flex-row">
              <span className="rounded-md border border-border bg-card px-4 py-3 text-sm">
                Next.js console
              </span>
              <ArrowRight className="hidden size-4 text-muted-foreground sm:block" />
              <ArrowDown className="size-4 text-muted-foreground sm:hidden" />
              <span className="rounded-md border border-primary/30 bg-primary/5 px-4 py-3 text-sm text-primary">
                FastAPI
              </span>
              <ArrowRight className="hidden size-4 text-muted-foreground sm:block" />
              <ArrowDown className="size-4 text-muted-foreground sm:hidden" />
              <div className="flex flex-wrap justify-center gap-3">
                <span className="rounded-md border border-border bg-card px-4 py-3 text-sm">
                  PostgreSQL + pgvector
                </span>
                <span className="rounded-md border border-border bg-card px-4 py-3 text-sm">
                  Redis
                </span>
              </div>
            </div>
            <p className="mt-4 text-sm leading-6 text-muted-foreground">
              The database and cache are reachable only inside the Compose
              network. Alembic runs before the API starts. These are application
              service checks, separate from synthetic device health.
            </p>
          </CardContent>
        </Card>
      ) : (
        <section
          aria-label="Delivery progress"
          className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-border bg-card p-5"
        >
          <div className="flex items-center gap-3">
            <span className="flex size-9 items-center justify-center rounded-md bg-primary/10 text-primary">
              <Check className="size-4" />
            </span>
            <div>
              <p className="text-sm font-medium">Phase 6 · Demo incident controls</p>
              <p className="mt-1 text-xs text-muted-foreground">
                Authenticated monitoring views, telemetry history, and alarm
                triage
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3 text-sm text-muted-foreground">
            <span>Next: Real-time updates</span>
            <ArrowRight className="size-4" />
          </div>
        </section>
      )}
    </div>
  );
}

function FlaskIcon() {
  return <ShieldCheck className="size-5 text-muted-foreground" />;
}
