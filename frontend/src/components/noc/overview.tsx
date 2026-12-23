"use client";
import Link from "next/link";
import { ArrowUpRight, Radio } from "lucide-react";
import {
  type Summary,
  type Device,
  type Page,
  type Performance,
  number,
  time,
} from "@/lib/noc";
import { usePoll } from "./use-poll";
import { useLive } from "./live-provider";
import {
  Empty,
  Events,
  Health,
  Incidents,
  Notice,
  PageTitle,
  Panel,
  Stat,
  Status,
} from "./common";
import { chartMetrics, MetricChart } from "./charts";
export function Overview() {
  const live = useLive();
  const summary = usePoll<Summary>("network/summary");
  const problems = usePoll<Page<Device>>(
    "devices?sort_by=health&order=asc&limit=5",
  );
  const metrics = usePoll<Performance>("performance?time_range=1h", 15000);
  const s = summary.data;
  return (
    <div className="space-y-5">
      <PageTitle
        title="NOC overview"
        description="A unified view of network health, alarms, and operations."
        updated={summary.updated}
        refresh={summary.refresh}
      />
      <Notice
        loading={!s && !summary.error}
        error={summary.error}
        retry={summary.refresh}
      />
      {s && (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border bg-card px-4 py-3 text-xs">
            <span className="flex items-center gap-2">
              <Radio className="size-4 text-primary" />
              Synthetic telemetry <Status value={s.simulator.status} />
            </span>
            <span className="text-muted-foreground">
              Observed {time(s.observed_at)} ·{" "}
              {live.status === "live"
                ? "Live via SSE"
                : "Polling while reconnecting"}
            </span>
          </div>
          {s.simulator.status !== "running" && (
            <div
              role="alert"
              className="rounded-lg border border-amber-400/30 p-4 text-sm text-amber-200"
            >
              Telemetry is {s.simulator.status}. Values below are the last
              stored observations.
            </div>
          )}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Stat
              label="NETWORK HEALTH"
              value={number(s.network_health, "%")}
              hint="Mean observed device health"
              tone="text-emerald-300"
            />
            <Stat
              label="MONITORED DEVICES"
              value={s.total_devices}
              hint={`${s.interfaces} interfaces · ${s.sites.length} sites`}
            />
            <Stat
              label="DEVICES UP"
              value={s.devices_up}
              hint={`${s.devices_degraded} degraded · ${s.devices_unknown} unknown`}
              tone="text-emerald-300"
            />
            <Stat
              label="DEVICES DOWN"
              value={s.devices_down}
              hint={`${s.active_alarms} active alarms`}
              tone={s.devices_down ? "text-red-300" : ""}
            />
          </div>
          <div className="grid gap-3 md:grid-cols-3">
            {["critical", "major", "warning"].map((severity) => (
              <Link
                href={`/alarms?severity=${severity}`}
                key={severity}
                className="flex items-center justify-between rounded-lg border bg-card px-5 py-3 hover:border-primary/50"
              >
                <Status value={severity} />
                <span className="text-xl font-semibold tabular-nums">
                  {s.alarm_severity_counts[severity] || 0}
                  <ArrowUpRight className="ml-4 inline size-4 text-muted-foreground" />
                </span>
              </Link>
            ))}
          </div>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
            <Stat label="Average CPU" value={number(s.average_cpu, "%")} />
            <Stat
              label="Average memory"
              value={number(s.average_memory, "%")}
            />
            <Stat
              label="Average latency"
              value={number(s.average_latency_ms, " ms")}
            />
            <Stat
              label="Packet loss"
              value={number(s.packet_loss_percent, "%", 2)}
            />
            <Stat
              label="Aggregate device bandwidth"
              value={number(s.bandwidth_mbps / 1000, " Gbps", 2)}
              hint="Device totals; not unique traffic"
            />
          </div>
          <div className="grid gap-5 xl:grid-cols-[1.4fr_1fr]">
            <div>
              <Notice
                loading={!metrics.data && !metrics.error}
                error={metrics.error}
                retry={metrics.refresh}
              />
              {metrics.data && (
                <MetricChart data={metrics.data} metric={chartMetrics[2]} />
              )}
            </div>
            <Panel title="Site health" href="/sites">
              <div className="divide-y">
                {s.sites.map((site) => (
                  <Link
                    className="block px-5 py-4 hover:bg-muted/30"
                    key={site.id}
                    href={`/devices?site_id=${site.id}`}
                  >
                    <div className="mb-3 flex justify-between text-sm">
                      <span>{site.name}</span>
                      <span className="text-xs text-muted-foreground">
                        {site.devices} devices · {site.active_alarms} alarms
                      </span>
                    </div>
                    <Health value={site.health_score} />
                  </Link>
                ))}
              </div>
            </Panel>
          </div>
          <div className="grid gap-5 xl:grid-cols-[1.4fr_1fr]">
            <Panel title="Latest events">
              <Events items={s.recent_events} />
            </Panel>
            <div className="space-y-5">
              <Panel
                title="Devices to investigate"
                href="/devices?sort_by=health&order=asc"
              >
                <Notice
                  loading={!problems.data && !problems.error}
                  error={problems.error}
                  retry={problems.refresh}
                />
                {problems.data &&
                  (problems.data.items.some((d) => d.status !== "up") ? (
                    <div className="divide-y">
                      {problems.data.items
                        .filter((d) => d.status !== "up")
                        .map((d) => (
                          <Link
                            href={`/devices/${d.id}`}
                            key={d.id}
                            className="flex items-center justify-between px-5 py-4 text-sm"
                          >
                            <span className="text-primary">
                              {d.hostname}
                              <span className="mt-1 block text-xs text-muted-foreground">
                                Health {number(d.health_score, "%")}
                              </span>
                            </span>
                            <Status value={d.status} />
                          </Link>
                        ))}
                    </div>
                  ) : (
                    <Empty>No unhealthy devices right now.</Empty>
                  ))}
              </Panel>
              <Panel title="Recent incidents">
                <Incidents items={s.recent_incidents} />
              </Panel>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
