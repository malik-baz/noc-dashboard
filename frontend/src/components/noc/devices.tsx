"use client";
import Link from "next/link";
import { useSearchParams, useRouter } from "next/navigation";
import {
  number,
  uptime,
  time,
  query,
  type Device,
  type Page,
  type Site,
} from "@/lib/noc";
import { usePoll } from "./use-poll";
import {
  Empty,
  Health,
  Notice,
  PageTitle,
  Pager,
  Panel,
  Select,
  Status,
} from "./common";
export function Devices() {
  const params = useSearchParams();
  const router = useRouter();
  const filters = {
    search: params.get("search") || "",
    site_id: params.get("site_id") || "",
    status: params.get("status") || "",
    device_type: params.get("device_type") || "",
    severity: params.get("severity") || "",
    sort_by: params.get("sort_by") || "hostname",
    order: params.get("order") || "asc",
    offset: params.get("offset") || "0",
  };
  const data = usePoll<Page<Device>>(
    `devices?${query({ ...filters, limit: 20 })}`,
  );
  const sites = usePoll<Site[]>("sites", 15000);
  function change(k: string, v: string) {
    router.replace(
      `/devices?${query({ ...filters, offset: k === "offset" ? v : "0", [k]: v })}`,
      { scroll: false },
    );
  }
  function sort(k: string) {
    router.replace(
      `/devices?${query({ ...filters, offset: "0", sort_by: k, order: filters.sort_by === k && filters.order === "asc" ? "desc" : "asc" })}`,
      { scroll: false },
    );
  }
  return (
    <>
      <PageTitle
        title="Device inventory"
        description="Explore device health and interface telemetry across the lab."
        updated={data.updated}
        refresh={data.refresh}
      />
      <div className="mb-5 flex flex-wrap items-end gap-3">
        <label className="flex flex-1 flex-col gap-1.5 text-xs text-muted-foreground">
          Search devices
          <input
            className="noc-input min-w-44"
            placeholder="Hostname or management IP"
            maxLength={80}
            value={filters.search}
            onChange={(e) => change("search", e.target.value)}
          />
        </label>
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
          label="Status"
          value={filters.status}
          onChange={(v) => change("status", v)}
          options={[
            ["", "All states"],
            ...["up", "down", "degraded", "unknown"].map(
              (v) => [v, v] as [string, string],
            ),
          ]}
        />
        <Select
          label="Device type"
          value={filters.device_type}
          onChange={(v) => change("device_type", v)}
          options={[
            ["", "All types"],
            ["router", "Router"],
            ["switch", "Switch"],
            ["firewall", "Firewall"],
            ["access_point", "Access point"],
          ]}
        />
        <Select
          label="Alarm severity"
          value={filters.severity}
          onChange={(v) => change("severity", v)}
          options={[
            ["", "Any severity"],
            ...["critical", "major", "warning", "info"].map(
              (v) => [v, v] as [string, string],
            ),
          ]}
        />
        <Link className="pb-2 text-xs text-primary" href="/devices">
          Clear filters
        </Link>
      </div>
      <Notice
        loading={!data.data && !data.error}
        error={data.error || sites.error}
        retry={() => {
          data.refresh();
          sites.refresh();
        }}
      />
      {data.data && (
        <Panel title={`Devices · ${data.data.total}`}>
          <div className="overflow-x-auto">
            <table className="noc-table">
              <thead>
                <tr>
                  {[
                    ["Hostname", "hostname"],
                    ["IP address", ""],
                    ["Type", ""],
                    ["Vendor / model", ""],
                    ["Site", ""],
                    ["Status", "status"],
                    ["Health", "health"],
                    ["CPU", "cpu"],
                    ["Memory", "memory"],
                    ["Latency", "latency"],
                    ["Uptime", ""],
                    ["Last seen", ""],
                  ].map(([label, key]) => (
                    <th
                      key={label}
                      aria-sort={
                        key && filters.sort_by === key
                          ? filters.order === "asc"
                            ? "ascending"
                            : "descending"
                          : undefined
                      }
                    >
                      {key ? (
                        <button onClick={() => sort(key)}>
                          {label}{" "}
                          {filters.sort_by === key
                            ? filters.order === "asc"
                              ? "↑"
                              : "↓"
                            : "↕"}
                        </button>
                      ) : (
                        label
                      )}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.data.items.map((d) => (
                  <tr key={d.id}>
                    <td>
                      <Link className="font-semibold" href={`/devices/${d.id}`}>
                        {d.hostname}
                      </Link>
                    </td>
                    <td className="font-mono text-muted-foreground">
                      {d.management_ip}
                    </td>
                    <td className="capitalize">
                      {d.device_type.replaceAll("_", " ")}
                    </td>
                    <td>
                      {d.vendor}
                      <span className="mt-1 block text-[10px] text-muted-foreground">
                        {d.model}
                      </span>
                    </td>
                    <td>
                      {sites.data?.find((s) => s.id === d.site_id)?.name ||
                        `Site ${d.site_id}`}
                    </td>
                    <td>
                      <Status value={d.status} />
                    </td>
                    <td>
                      <Health value={d.health_score} />
                    </td>
                    <td>{number(d.cpu_percent, "%")}</td>
                    <td>{number(d.memory_percent, "%")}</td>
                    <td>{number(d.latency_ms, " ms")}</td>
                    <td>{uptime(d.uptime_seconds)}</td>
                    <td className="text-muted-foreground">
                      {time(d.last_seen)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!data.data.items.length && (
            <Empty>No devices match. Try clearing the filters.</Empty>
          )}
          <Pager
            total={data.data.total}
            offset={data.data.offset}
            setOffset={(v) => change("offset", String(v))}
          />
        </Panel>
      )}
    </>
  );
}
