export type User = { id: number; username: string; role: "admin" | "readonly" };
export type Device = {
  id: number;
  hostname: string;
  management_ip: string;
  device_type: string;
  vendor: string;
  model: string;
  serial_number: string;
  software_version: string;
  site_id: number;
  role: string;
  status: string;
  health_score: number;
  cpu_percent: number | null;
  memory_percent: number | null;
  temperature_c: number | null;
  latency_ms: number | null;
  packet_loss_percent: number;
  bandwidth_mbps: number;
  uptime_seconds: number;
  observed_at: string | null;
  last_seen: string | null;
};
export type Site = {
  id: number;
  name: string;
  code: string;
  description: string;
  devices: number;
  devices_down: number;
  devices_degraded: number;
  active_alarms: number;
  health_score: number | null;
  average_latency_ms: number | null;
  packet_loss_percent: number | null;
};
export type Alarm = {
  id: number;
  device_id: number;
  site_name: string | null;
  device_name: string | null;
  severity: string;
  category: string;
  alarm_type: string;
  message: string;
  first_seen: string;
  last_updated: string;
  resolved_at: string | null;
  resolution_source: "operator" | "recovery" | null;
  status: string;
  acknowledged: boolean;
  acknowledged_by: string | null;
};
export type Event = {
  id: number;
  device_id: number | null;
  device_name: string | null;
  event_type: string;
  severity: string;
  message: string;
  occurred_at: string;
};
export type Incident = {
  id: number;
  title: string;
  status: string;
  severity: string;
  device_id: number;
  started_at: string;
  ended_at: string | null;
  probable_cause: string | null;
  impact: string | null;
  resolution: string | null;
};
export type Interface = {
  id: number;
  name: string;
  description: string;
  admin_state: string;
  oper_state: string;
  speed_mbps: number;
  utilization_percent: number;
  errors: number;
  connected_device_id: number | null;
};
export type TopologyNode = Pick<
  Device,
  "id" | "hostname" | "device_type" | "site_id" | "status" | "health_score"
>;
export type TopologyLink = {
  id: number;
  source_device_id: number;
  target_device_id: number;
  link_type: "wan" | "peer" | "uplink" | "security" | "access" | "wireless";
  description: string;
};
export type Topology = {
  observed_at: string | null;
  sites: Site[];
  nodes: TopologyNode[];
  links: TopologyLink[];
};
export type Page<T> = {
  items: T[];
  total: number;
  limit: number;
  offset: number;
};
export type Summary = {
  observed_at: string | null;
  total_devices: number;
  interfaces: number;
  devices_up: number;
  devices_down: number;
  devices_degraded: number;
  devices_unknown: number;
  network_health: number | null;
  average_cpu: number | null;
  average_memory: number | null;
  average_latency_ms: number | null;
  packet_loss_percent: number | null;
  bandwidth_mbps: number;
  active_alarms: number;
  alarm_severity_counts: Record<string, number>;
  sites: Site[];
  recent_events: Event[];
  recent_incidents: Incident[];
  simulator: { status: string; age_seconds: number | null };
};
export type MetricKey =
  | "cpu_percent"
  | "memory_percent"
  | "latency_ms"
  | "packet_loss_percent"
  | "bandwidth_mbps"
  | "interface_bandwidth_mbps"
  | "interface_errors_per_second"
  | "availability_percent";
export type Point = { recorded_at: string } & Record<MetricKey, number | null>;
export type Performance = {
  since: string;
  until: string;
  resolution_seconds: number;
  aggregation: string;
  scope_devices: number;
  populated_buckets: number;
  items: Point[];
};
export type ManagementReport = {
  title: string;
  period_label: string;
  period_start: string;
  cutoff: string;
  evidence_start: string;
  executive_summary: string;
  kpis: {
    availability_percent: number | null;
    total_devices: number;
    healthy_devices: number;
    degraded_devices: number;
    down_devices: number;
    total_incidents: number;
    critical_incidents: number;
    active_alarms: number;
    mttr_minutes: number | null;
    average_latency_ms: number | null;
    average_packet_loss_percent: number | null;
  };
  major_incidents: {
    id: number;
    name: string;
    severity: string;
    status: string;
    sites: string[];
    affected_device_count: number;
    started_at: string;
    resolved_at: string | null;
    duration_minutes: number;
  }[];
  sites_requiring_attention: {
    id: number;
    name: string;
    health_score: number | null;
    devices_down: number;
    devices_degraded: number;
    active_alarms: number;
    significant_incidents: number;
  }[];
  recommendations: string[];
  unavailable_kpis: string[];
  methodology_note: string;
};
export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}
export async function api<T>(
  path: string,
  signal?: AbortSignal,
  body?: unknown,
): Promise<T> {
  const res = await fetch(`/api/noc/${path}`, {
    signal,
    cache: "no-store",
    credentials: "same-origin",
    ...(body !== undefined
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-NOC-Request": "1" },
          body: JSON.stringify(body),
        }
      : {}),
  });
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new ApiError(
      res.status,
      typeof data.detail === "string"
        ? data.detail
        : `Request failed (${res.status})`,
    );
  }
  return res.status === 204 ? (undefined as T) : res.json();
}
export function query(values: Record<string, string | number | undefined>) {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(values))
    if (v !== undefined && v !== "") q.set(k, String(v));
  return q.toString();
}
export function number(
  value: number | null | undefined,
  unit = "",
  digits = 1,
) {
  return value == null
    ? "—"
    : `${value.toLocaleString(undefined, { maximumFractionDigits: digits })}${unit}`;
}
export function time(value: string | null | undefined) {
  return value
    ? new Date(value).toLocaleString(undefined, {
        month: "short",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      })
    : "Not observed";
}
export function uptime(seconds: number) {
  return `${Math.floor(seconds / 86400)}d ${Math.floor((seconds % 86400) / 3600)}h ${Math.floor((seconds % 3600) / 60)}m`;
}
