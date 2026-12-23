"use client";

import { AlertTriangle, CheckCircle2, Printer } from "lucide-react";
import { Button } from "@/components/ui/button";
import { type ManagementReport as Report, number, time } from "@/lib/noc";
import { Empty, Notice, PageTitle, Panel, Stat, Status } from "./common";
import { usePoll } from "./use-poll";

export function ManagementReport() {
  const state = usePoll<Report>("reports/management-24h", 15000);
  const report = state.data;
  return (
    <div className="management-report">
      <div className="no-print">
        <PageTitle
          title="Management Report — Last 24 Hours"
          description="Deterministic summary from retained synthetic network history."
          updated={state.updated}
          refresh={state.refresh}
        />
      </div>
      <Notice
        error={state.error}
        loading={!report && !state.error}
        retry={state.refresh}
      />
      {report && (
        <div className="space-y-6">
          <header className="report-print-header flex flex-wrap items-start justify-between gap-4">
            <div>
              <p className="text-xs font-semibold tracking-[.18em] text-primary">
                MANAGEMENT REPORT
              </p>
              <h1 className="mt-2 text-2xl font-semibold">{report.title}</h1>
              <p className="mt-2 text-sm text-muted-foreground">
                {time(report.period_start)} — {time(report.cutoff)}
              </p>
            </div>
            <Button
              className="no-print"
              variant="outline"
              onClick={() => window.print()}
            >
              <Printer className="size-4" /> Print / Save as PDF
            </Button>
          </header>

          <Panel title="Executive Summary">
            <p className="p-5 text-sm leading-7">{report.executive_summary}</p>
          </Panel>

          <section
            aria-label="Management KPIs"
            className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5"
          >
            <Stat
              label="Network Availability"
              value={number(report.kpis.availability_percent, "%", 2)}
              hint="Observed device reachability"
            />
            <Stat label="Total Devices" value={report.kpis.total_devices} />
            <Stat
              label="Healthy Devices"
              value={report.kpis.healthy_devices}
              tone="text-emerald-300"
            />
            <Stat
              label="Degraded Devices"
              value={report.kpis.degraded_devices}
              tone={report.kpis.degraded_devices ? "text-amber-300" : ""}
            />
            <Stat
              label="Down Devices"
              value={report.kpis.down_devices}
              tone={report.kpis.down_devices ? "text-red-300" : ""}
            />
            <Stat
              label="Incidents"
              value={report.kpis.total_incidents}
              hint="Overlapping the period"
            />
            <Stat
              label="Critical Incidents"
              value={report.kpis.critical_incidents}
            />
            <Stat label="Active Alarms" value={report.kpis.active_alarms} />
            <Stat
              label="MTTR"
              value={number(report.kpis.mttr_minutes, " min", 1)}
              hint="Resolved incident cohort"
            />
            <Stat
              label="Average Latency"
              value={number(report.kpis.average_latency_ms, " ms", 1)}
            />
            <Stat
              label="Average Packet Loss"
              value={number(report.kpis.average_packet_loss_percent, "%", 2)}
            />
          </section>

          <Panel title="Major Incidents">
            {report.major_incidents.length ? (
              <div className="overflow-x-auto">
                <table className="noc-table">
                  <thead>
                    <tr>
                      <th>Incident</th>
                      <th>Severity</th>
                      <th>Status</th>
                      <th>Site</th>
                      <th>Affected</th>
                      <th>Started</th>
                      <th>Resolved</th>
                      <th>Duration</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.major_incidents.map((incident) => (
                      <tr key={incident.id}>
                        <td className="font-medium">{incident.name}</td>
                        <td>
                          <Status value={incident.severity} />
                        </td>
                        <td>
                          <Status value={incident.status} />
                        </td>
                        <td>{incident.sites.join(", ") || "Unavailable"}</td>
                        <td>{incident.affected_device_count}</td>
                        <td>{time(incident.started_at)}</td>
                        <td>
                          {incident.resolved_at
                            ? time(incident.resolved_at)
                            : "Ongoing"}
                        </td>
                        <td>{number(incident.duration_minutes, " min", 1)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <Empty>
                No major or critical incidents overlapped this period.
              </Empty>
            )}
          </Panel>

          <div className="grid gap-6 lg:grid-cols-2">
            <Panel title="Sites Requiring Attention">
              {report.sites_requiring_attention.length ? (
                <div className="divide-y divide-border">
                  {report.sites_requiring_attention.map((site) => (
                    <div
                      className="flex items-start justify-between gap-4 p-5"
                      key={site.id}
                    >
                      <div>
                        <p className="font-medium">{site.name}</p>
                        <p className="mt-1 text-xs text-muted-foreground">
                          {site.significant_incidents} significant incidents ·{" "}
                          {site.active_alarms} active alarms
                        </p>
                      </div>
                      <div className="text-right text-xs">
                        <p>
                          {site.devices_down} down · {site.devices_degraded}{" "}
                          degraded
                        </p>
                        <p className="mt-1 text-muted-foreground">
                          Health {number(site.health_score, "%", 0)}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="flex items-center gap-3 p-5 text-sm text-emerald-300">
                  <CheckCircle2 className="size-4" />
                  No sites currently require attention.
                </div>
              )}
            </Panel>
            <Panel title="Management Recommendations">
              <ol className="space-y-3 p-5">
                {report.recommendations.map((recommendation, index) => (
                  <li
                    className="flex gap-3 text-sm leading-6"
                    key={recommendation}
                  >
                    <span className="font-mono text-primary">{index + 1}.</span>
                    {recommendation}
                  </li>
                ))}
              </ol>
            </Panel>
          </div>

          <section className="rounded-lg border bg-card p-4 text-xs leading-5 text-muted-foreground">
            {report.unavailable_kpis.length > 0 && (
              <p className="mb-2 flex items-center gap-2 text-amber-200">
                <AlertTriangle className="size-4" />
                Unavailable: {report.unavailable_kpis.join(", ")}
              </p>
            )}
            <p>{report.methodology_note}</p>
          </section>
        </div>
      )}
    </div>
  );
}
