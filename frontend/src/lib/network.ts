import { z } from "zod";

const count = z.number().int().nonnegative();
const percent = z.number().min(0).max(100).nullable();
export const networkSchema = z.object({
  observed_at: z.iso.datetime().nullable(),
  simulator: z.object({
    status: z.enum(["waiting", "running", "stale"]),
    source: z.literal("synthetic"),
    sequence: count,
    tick_seconds: z.number().positive(),
    history_seconds: z.number().positive(),
    retention_hours: z.number().positive(),
    automatic_incidents: z.boolean(),
  }),
  total_devices: count,
  interfaces: count,
  devices_up: count,
  devices_down: count,
  devices_degraded: count,
  devices_unknown: count,
  network_health: percent,
  average_cpu: percent,
  average_memory: percent,
  average_latency_ms: z.number().nonnegative().nullable(),
  packet_loss_percent: percent,
  active_alarms: count,
  recent_events: z
    .array(
      z.object({
        id: count,
        severity: z.enum(["critical", "major", "warning", "info"]),
        message: z.string(),
        occurred_at: z.iso.datetime(),
      }),
    )
    .max(8),
});

export type NetworkSummary = z.infer<typeof networkSchema>;
