"use client";

import { useEffect, useState } from "react";
import { Activity, Clock3, LoaderCircle, RefreshCw } from "lucide-react";
import { networkSchema, type NetworkSummary } from "@/lib/network";
import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

const format = (value: number | null, unit = "%") =>
  value === null ? "—" : `${value.toFixed(1)}${unit}`;
const time = (value: string) =>
  new Date(value).toLocaleTimeString("en-GB", { timeZone: "UTC" });

export function SimulationStatus() {
  const [data, setData] = useState<NetworkSummary | null>(null);
  const [error, setError] = useState(false);
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function load() {
      try {
        const response = await fetch("/api/network", {
          cache: "no-store",
          signal: AbortSignal.any([
            controller.signal,
            AbortSignal.timeout(10_000),
          ]),
        });
        if (!response.ok) throw new Error("Unavailable");
        const next = networkSchema.parse(await response.json());
        if (!controller.signal.aborted) {
          setData(next);
          setError(false);
        }
      } catch {
        if (!controller.signal.aborted) {
          setData(null);
          setError(true);
        }
      } finally {
        if (!controller.signal.aborted) timer = setTimeout(load, 5_000);
      }
    }
    void load();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [retry]);

  const running = data?.simulator.status === "running";
  return (
    <Card className="overflow-hidden" aria-label="Synthetic network status">
      <CardHeader className="flex-wrap gap-3 border-b border-border">
        <div>
          <CardTitle>Network simulator</CardTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            Synthetic observations · 4 fictional sites
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge
            className={cn(
              running
                ? "border-emerald-400/20 text-emerald-400"
                : "text-amber-300",
            )}
          >
            <Activity className="size-3" />
            {running
              ? "Collecting"
              : data?.simulator.status === "stale"
                ? "Simulator stale"
                : error
                  ? "Unavailable"
                  : "Waiting"}
          </Badge>
          <Button
            size="icon"
            variant="ghost"
            aria-label="Refresh network observations"
            onClick={() => setRetry((v) => v + 1)}
          >
            <RefreshCw className="size-4" />
          </Button>
        </div>
      </CardHeader>
      <CardContent className="pt-5">
        {error ? (
          <div
            role="alert"
            className="rounded-md border border-amber-500/20 bg-amber-500/5 p-4 text-sm text-amber-200"
          >
            Network observations are unavailable. Check the backend and
            simulator, then refresh. Retrying automatically.
          </div>
        ) : !data ? (
          <div
            className="flex min-h-64 items-center justify-center gap-3 text-sm text-muted-foreground"
            role="status"
          >
            <LoaderCircle className="size-4 animate-spin" />
            Loading network observations…
          </div>
        ) : (
          <div className="space-y-5">
            {!running && (
              <p
                role="status"
                className="rounded-md border border-amber-500/20 bg-amber-500/5 p-3 text-sm text-amber-200"
              >
                {data.simulator.status === "stale"
                  ? "Telemetry has stopped arriving. These are the last recorded device states."
                  : "Inventory is ready. Waiting for the first simulator observation."}
              </p>
            )}
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {[
                ["Devices", data.total_devices, "text-foreground"],
                ["Up", data.devices_up, "text-emerald-400"],
                ["Degraded", data.devices_degraded, "text-amber-400"],
                ["Down", data.devices_down, "text-red-400"],
              ].map(([label, value, color]) => (
                <div
                  key={label}
                  className="rounded-md border border-border bg-background/50 p-3"
                >
                  <p className="text-xs text-muted-foreground">{label}</p>
                  <p
                    className={cn(
                      "mt-2 font-mono text-2xl font-semibold",
                      color,
                    )}
                  >
                    {value}
                  </p>
                </div>
              ))}
            </div>
            <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-muted-foreground">
              <span>{data.interfaces} interfaces</span>
              <span>{data.devices_unknown} unknown devices</span>
              <span className={cn(data.active_alarms > 0 && "text-amber-400")}>
                {data.active_alarms} active alarms
              </span>
              <span>
                Health{" "}
                <strong className="text-foreground">
                  {format(data.network_health)}
                </strong>
              </span>
            </div>
            <dl className="grid grid-cols-2 gap-4 border-y border-border py-4 sm:grid-cols-4">
              {[
                ["Average CPU", format(data.average_cpu)],
                ["Memory", format(data.average_memory)],
                ["Latency", format(data.average_latency_ms, " ms")],
                ["Packet loss", format(data.packet_loss_percent)],
              ].map(([label, value]) => (
                <div key={label}>
                  <dt className="text-xs text-muted-foreground">{label}</dt>
                  <dd className="mt-1 font-mono text-sm">{value}</dd>
                </div>
              ))}
            </dl>
            <div>
              <p className="mb-3 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                Latest events
              </p>
              {data.recent_events.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No events recorded yet.
                </p>
              ) : (
                <ul className="space-y-3">
                  {data.recent_events.slice(0, 3).map((event) => (
                    <li
                      key={event.id}
                      className="flex items-start gap-2.5 text-xs"
                    >
                      <span
                        className={cn(
                          "mt-1 size-1.5 shrink-0 rounded-full",
                          event.severity === "critical"
                            ? "bg-red-400"
                            : event.severity === "info"
                              ? "bg-primary"
                              : "bg-amber-400",
                        )}
                      />
                      <span className="min-w-0 flex-1 break-words leading-5">
                        {event.message}
                      </span>
                      <time
                        className="shrink-0 pt-0.5 font-mono text-muted-foreground"
                        dateTime={event.occurred_at}
                      >
                        {time(event.occurred_at)}
                      </time>
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
              <Clock3 className="size-3" />
              {data.observed_at ? (
                <span>Observed {time(data.observed_at)} UTC</span>
              ) : (
                <span>No observation yet</span>
              )}
              <span>· Tick {data.simulator.sequence}</span>
              <span>· 5s refresh</span>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
