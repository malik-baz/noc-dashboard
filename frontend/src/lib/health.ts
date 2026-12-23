import { z } from "zod";

export const checkSchema = z.object({
  status: z.enum(["healthy", "unhealthy"]),
  detail: z.string(),
  latency_ms: z.number().nonnegative().nullable().optional(),
});

export const readinessSchema = z.object({
  status: z.enum(["ready", "degraded"]),
  checked_at: z.iso.datetime(),
  version: z.string(),
  environment: z.enum(["development", "test"]),
  data_source: z.literal("synthetic"),
  phase: z.number().int(),
  checks: z.object({
    api: checkSchema,
    postgres: checkSchema,
    pgvector: checkSchema,
    redis: checkSchema,
    schema: checkSchema,
  }),
});

export type ReadinessReport = z.infer<typeof readinessSchema>;
export type ComponentCheck = z.infer<typeof checkSchema>;
export type ServiceKey = keyof ReadinessReport["checks"];
