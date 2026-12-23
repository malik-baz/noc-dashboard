// @vitest-environment node
import { afterEach, expect, it, vi } from "vitest";
import { GET } from "./route";
import { networkReport } from "@/test/fixtures";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

it("uses the fixed internal summary endpoint, validates and strips unused fields", async () => {
  vi.stubEnv("BACKEND_INTERNAL_URL", "http://backend:8000");
  const fetch = vi.fn().mockResolvedValue({
    status: 200,
    json: async () => ({ ...networkReport, internal: "unused" }),
  });
  vi.stubGlobal("fetch", fetch);
  const response = await GET();
  expect(response.status).toBe(200);
  expect(fetch.mock.calls[0][0].toString()).toBe(
    "http://backend:8000/api/v1/network/summary",
  );
  expect(response.headers.get("Cache-Control")).toBe("no-store");
  expect(await response.json()).not.toHaveProperty("internal");
});

it.each([
  { status: 503, json: async () => ({ secret: "internal" }) },
  { status: 200, json: async () => ({ ...networkReport, average_cpu: 900 }) },
  {
    status: 200,
    json: async () => ({ ...networkReport, simulator: { source: "snmp" } }),
  },
])("rejects unavailable or invalid upstream data", async (upstream) => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(upstream));
  const response = await GET();
  expect(response.status).toBe(502);
  expect(await response.text()).not.toContain("secret");
});

it("sanitizes upstream connection errors", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockRejectedValue(new Error("private-credentials")),
  );
  const response = await GET();
  expect(response.status).toBe(502);
  expect(await response.text()).not.toContain("private-credentials");
});
