"use client";
import Link from "next/link";
import { useState } from "react";
import {
  type Alarm,
  type Device,
  type Event,
  type Incident,
  type Interface,
  type Page,
  type Performance,
  type Site,
  number,
  time,
  uptime,
} from "@/lib/noc";
import { usePoll } from "./use-poll";
import {
  Empty,
  Events,
  Health,
  Incidents,
  Notice,
  PageTitle,
  Panel,
  Select,
  Stat,
  Status,
} from "./common";
import { AlarmTable } from "./alarms";
import { chartMetrics, MetricChart } from "./charts";
import { ranges } from "./performance";
export function DeviceDetail({ id }: { id: string }) {
  const [range, setRange] = useState("1h");
  const device = usePoll<Device>(`devices/${id}`);
  const sites = usePoll<Site[]>("sites", 15000);
  const interfaces = usePoll<Interface[]>(`devices/${id}/interfaces`);
  const alarms = usePoll<Page<Alarm>>(`alarms?device_id=${id}&limit=200`);
  const events = usePoll<Page<Event>>(
    `events?device_id=${id}&minutes=1440&limit=20`,
  );
  const incidents = usePoll<Page<Incident>>(
    `incidents?device_id=${id}&limit=20`,
  );
  const metrics = usePoll<Performance>(
    `performance?device_id=${id}&time_range=${range}`,
    15000,
  );
  const inventory = usePoll<Page<Device>>("devices?limit=200", 30000);
  const d = device.data;
  function refresh() {
    device.refresh();
    interfaces.refresh();
    alarms.refresh();
    events.refresh();
    incidents.refresh();
    metrics.refresh();
  }
  return (
    <div className="space-y-5">
      <Link href="/devices" className="text-xs text-primary">
        ← Device inventory
      </Link>
      <PageTitle
        title={d?.hostname || "Device details"}
        description={
          d
            ? `${d.management_ip} · ${d.model} · ${sites.data?.find((s) => s.id === d.site_id)?.name || `Site ${d.site_id}`}`
            : "Device identity and observed telemetry"
        }
        updated={device.updated}
        refresh={refresh}
      />
      <Notice
        error={device.error || sites.error}
        loading={!d && !device.error}
        retry={refresh}
      />
      {d && (
        <>
          <Panel title="Device identity">
            <div className="grid gap-6 p-5 md:grid-cols-[1fr_3fr]">
              <div className="space-y-4">
                <Status value={d.status} />
                <Health value={d.observed_at ? d.health_score : null} />
                <p className="text-xs text-muted-foreground">
                  Uptime {uptime(d.uptime_seconds)}
                </p>
                <p className="text-xs text-muted-foreground">
                  Observed {time(d.observed_at)}
                </p>
                <p className="text-xs text-muted-foreground">
                  Last seen {time(d.last_seen)}
                </p>
              </div>
              <dl className="grid grid-cols-2 gap-4 lg:grid-cols-3">
                {[
                  ["Vendor", d.vendor],
                  ["Model", d.model],
                  ["Device type", d.device_type.replaceAll("_", " ")],
                  ["Fictional serial", d.serial_number],
                  ["Software", d.software_version],
                  ["Role", d.role],
                ].map(([k, v]) => (
                  <div key={k}>
                    <dt className="text-xs text-muted-foreground">{k}</dt>
                    <dd className="mt-2 text-sm">{v}</dd>
                  </div>
                ))}
              </dl>
            </div>
          </Panel>
          <div className="grid gap-3 sm:grid-cols-3 xl:grid-cols-6">
            {[
              ["CPU", number(d.cpu_percent, "%")],
              ["Memory", number(d.memory_percent, "%")],
              ["Temperature", number(d.temperature_c, " °C")],
              ["Latency", number(d.latency_ms, " ms")],
              ["Packet loss", number(d.packet_loss_percent, "%", 2)],
              ["Bandwidth", number(d.bandwidth_mbps, " Mbps")],
            ].map(([k, v]) => (
              <Stat key={k} label={k} value={v} />
            ))}
          </div>
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="font-semibold">Historical telemetry</h2>
              <p className="mt-1 text-xs text-muted-foreground">
                Gaps are unobserved time. Charts refresh every 15 seconds.
              </p>
            </div>
            <Select
              label="History range"
              value={range}
              onChange={setRange}
              options={ranges}
            />
          </div>
          <Notice
            error={metrics.error}
            loading={!metrics.data && !metrics.error}
            retry={metrics.refresh}
          />
          {metrics.data && (
            <>
              <p className="text-xs leading-5 text-muted-foreground">
                {metrics.data.aggregation}
              </p>
              <div className="grid gap-4 lg:grid-cols-2">
                {chartMetrics.slice(0, 5).map((m) => (
                  <MetricChart
                    key={m.key}
                    data={metrics.data!}
                    metric={m}
                    compact
                  />
                ))}
              </div>
            </>
          )}
          <Panel title={`Interfaces · ${interfaces.data?.length ?? "…"}`}>
            <Notice
              error={interfaces.error || inventory.error}
              loading={!interfaces.data && !interfaces.error}
              retry={interfaces.refresh}
            />
            {interfaces.data && (
              <>
                <div className="overflow-x-auto">
                  <table className="noc-table">
                    <thead>
                      <tr>
                        {[
                          "Interface",
                          "Description",
                          "Admin",
                          "Operational",
                          "Speed",
                          "Utilization",
                          "Errors (counter)",
                          "Connected device",
                        ].map((k) => (
                          <th key={k}>{k}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {interfaces.data.map((i) => (
                        <tr key={i.id}>
                          <td className="font-mono">{i.name}</td>
                          <td>{i.description}</td>
                          <td>
                            <Status
                              value={
                                i.admin_state === "down" ? "admin down" : "up"
                              }
                            />
                          </td>
                          <td>
                            <Status
                              value={
                                i.admin_state === "down"
                                  ? "excluded"
                                  : i.oper_state
                              }
                            />
                          </td>
                          <td>{number(i.speed_mbps, " Mbps", 0)}</td>
                          <td>{number(i.utilization_percent, "%")}</td>
                          <td>{i.errors.toLocaleString()}</td>
                          <td>
                            {i.connected_device_id ? (
                              <Link href={`/devices/${i.connected_device_id}`}>
                                {inventory.data?.items.find(
                                  (n) => n.id === i.connected_device_id,
                                )?.hostname ||
                                  `Device ${i.connected_device_id}`}
                              </Link>
                            ) : (
                              "—"
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {interfaces.data.length === 0 && (
                  <Empty>No interfaces recorded.</Empty>
                )}
              </>
            )}
          </Panel>
          <Panel title="Active alarms">
            <Notice
              error={alarms.error}
              loading={!alarms.data && !alarms.error}
              retry={alarms.refresh}
            />
            {alarms.data && (
              <AlarmTable items={alarms.data.items} refresh={refresh} />
            )}
          </Panel>
          <div className="grid gap-5 xl:grid-cols-2">
            <Panel title="Recent events · last 24h / latest 20">
              <Notice
                error={events.error}
                loading={!events.data && !events.error}
                retry={events.refresh}
              />
              {events.data && <Events items={events.data.items} />}
            </Panel>
            <Panel title="Incident history · latest 20">
              <Notice
                error={incidents.error}
                loading={!incidents.data && !incidents.error}
                retry={incidents.refresh}
              />
              {incidents.data && <Incidents items={incidents.data.items} />}
            </Panel>
          </div>
        </>
      )}
    </div>
  );
}
