import type { ReadinessReport } from "@/lib/health";
import type { NetworkSummary } from "@/lib/network";

export const readyReport: ReadinessReport = {
  status: "ready",
  checked_at: "2026-09-14T10:15:00Z",
  version: "0.7.0",
  environment: "test",
  data_source: "synthetic",
  phase: 7,
  checks: {
    api: {
      status: "healthy",
      detail: "API accepting requests",
      latency_ms: null,
    },
    postgres: {
      status: "healthy",
      detail: "Database reachable",
      latency_ms: 2.1,
    },
    pgvector: {
      status: "healthy",
      detail: "Vector extension enabled",
      latency_ms: 1.3,
    },
    redis: { status: "healthy", detail: "Cache reachable", latency_ms: 0.8 },
    schema: {
      status: "healthy",
      detail: "Migrations applied",
      latency_ms: 1.2,
    },
  },
};

export const networkReport: NetworkSummary = {
  observed_at: "2026-09-14T10:15:00Z",
  simulator: {
    status: "running",
    source: "synthetic",
    sequence: 12,
    tick_seconds: 5,
    history_seconds: 15,
    retention_hours: 24,
    automatic_incidents: true,
  },
  total_devices: 64,
  interfaces: 232,
  devices_up: 63,
  devices_down: 0,
  devices_degraded: 1,
  devices_unknown: 0,
  network_health: 98.5,
  average_cpu: 42.3,
  average_memory: 49.1,
  average_latency_ms: 10.2,
  packet_loss_percent: 0.2,
  active_alarms: 1,
  recent_events: [
    {
      id: 70,
      severity: "major",
      message: "CORE-SW-01: high CPU at 85%.",
      occurred_at: "2026-09-14T10:15:00Z",
    },
  ],
};
