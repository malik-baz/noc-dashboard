"use client";
import { useRouter, useSearchParams } from "next/navigation";
import {
  query,
  time,
  type Device,
  type Page,
  type Performance as PerformanceData,
  type Site,
} from "@/lib/noc";
import { usePoll } from "./use-poll";
import { Notice, PageTitle, Select } from "./common";
import { chartMetrics, MetricChart } from "./charts";
export const ranges: [string, string][] = [
  ["15m", "15 minutes"],
  ["1h", "1 hour"],
  ["6h", "6 hours"],
  ["24h", "24 hours"],
  ["7d", "7 days"],
];
export function Performance() {
  const params = useSearchParams();
  const router = useRouter();
  const filters = {
    site_id: params.get("site_id") || "",
    device_id: params.get("device_id") || "",
    time_range: params.get("time_range") || "1h",
  };
  const data = usePoll<PerformanceData>(`performance?${query(filters)}`, 15000);
  const sites = usePoll<Site[]>("sites", 15000);
  const devices = usePoll<Page<Device>>(
    `devices?${query({ site_id: filters.site_id, limit: 200 })}`,
    15000,
  );
  function change(k: string, v: string) {
    router.replace(
      `/performance?${query({ ...filters, ...(k === "site_id" ? { device_id: "" } : {}), [k]: v })}`,
      { scroll: false },
    );
  }
  return (
    <>
      <PageTitle
        title="Network performance"
        description="Historical telemetry with explicit scope and observation coverage."
        updated={data.updated}
        refresh={data.refresh}
      />
      <div className="mb-5 flex flex-wrap gap-3">
        <Select
          label="Site"
          value={filters.site_id}
          onChange={(v) => change("site_id", v)}
          options={[
            ["", "All sites"],
            ...(sites.data || []).map(
              (s) => [String(s.id), s.name] as [string, string],
            ),
          ]}
        />
        <Select
          label="Device"
          value={filters.device_id}
          onChange={(v) => change("device_id", v)}
          options={[
            ["", "All devices"],
            ...(devices.data?.items || []).map(
              (d) => [String(d.id), d.hostname] as [string, string],
            ),
          ]}
        />
        <Select
          label="Time range"
          value={filters.time_range}
          onChange={(v) => change("time_range", v)}
          options={ranges}
        />
      </div>
      <Notice
        error={data.error || sites.error || devices.error}
        loading={!data.data && !data.error}
        retry={() => {
          data.refresh();
          sites.refresh();
          devices.refresh();
        }}
      />
      {data.data && (
        <>
          <div className="mb-5 rounded-lg border bg-card p-4 text-xs leading-6 text-muted-foreground">
            <p className="mb-1 text-foreground">
              {data.data.scope_devices} devices · {data.data.resolution_seconds}
              s buckets · {data.data.populated_buckets}/{data.data.items.length}{" "}
              buckets contain device observations
            </p>
            <p>
              {time(data.data.since)} → {time(data.data.until)}
            </p>
            <p>
              {data.data.aggregation} Blank periods represent missing
              observations, not zero traffic.
            </p>
          </div>
          <div className="grid gap-5 xl:grid-cols-2">
            {chartMetrics.map((m) => (
              <MetricChart key={m.key} data={data.data!} metric={m} />
            ))}
          </div>
        </>
      )}
    </>
  );
}
