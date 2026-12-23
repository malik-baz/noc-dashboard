// @vitest-environment node
import { afterEach, expect, it, vi } from "vitest";
import { GET } from "./route";
import { readyReport } from "@/test/fixtures";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

it("requests only the fixed backend readiness endpoint and disables caching", async () => {
  vi.stubEnv("BACKEND_INTERNAL_URL", "http://backend:8000");
  const fetch = vi
    .fn()
    .mockResolvedValue({ status: 200, json: async () => readyReport });
  vi.stubGlobal("fetch", fetch);
  const response = await GET();
  expect(response.status).toBe(200);
  expect(fetch.mock.calls[0][0].toString()).toBe(
    "http://backend:8000/health/ready",
  );
  expect(response.headers.get("Cache-Control")).toBe("no-store");
});

it("preserves a valid degraded report", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      status: 503,
      json: async () => ({ ...readyReport, status: "degraded" }),
    }),
  );
  const response = await GET();
  expect(response.status).toBe(503);
});

it("sanitizes backend failures", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockRejectedValue(new Error("secret internal endpoint")),
  );
  const response = await GET();
  expect(response.status).toBe(502);
  expect(await response.text()).not.toContain("secret");
});

it("rejects an invalid backend response", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      status: 200,
      json: async () => ({ status: "ready" }),
    }),
  );
  expect((await GET()).status).toBe(502);
});
