// @vitest-environment node
import { afterEach, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";
import { GET, POST } from "./route";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

const context = (path: string[]) => ({ params: Promise.resolve({ path }) });

it("rejects unlisted routes before contacting the backend", async () => {
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  const response = await GET(
    new NextRequest("http://localhost:3000/api/noc/../../secrets"),
    context(["..", "..", "secrets"]),
  );
  expect(response.status).toBe(404);
  expect(fetch).not.toHaveBeenCalled();
});

it("forwards only a valid session cookie to a fixed endpoint", async () => {
  vi.stubEnv("BACKEND_INTERNAL_URL", "http://backend:8000");
  const fetch = vi.fn().mockResolvedValue({
    status: 200,
    headers: new Headers(),
    text: async () => '{"items":[]}',
  });
  vi.stubGlobal("fetch", fetch);
  const token = "a".repeat(64);
  const response = await GET(
    new NextRequest("http://localhost:3000/api/noc/devices?limit=1", {
      headers: { Cookie: `noc_session=${token}; analytics=not-forwarded` },
    }),
    context(["devices"]),
  );
  expect(response.status).toBe(200);
  expect(fetch.mock.calls[0][0].toString()).toBe(
    "http://backend:8000/api/v1/devices?limit=1",
  );
  expect(fetch.mock.calls[0][1].headers.get("Cookie")).toBe(
    `noc_session=${token}`,
  );
});

it("rejects cross-site alarm actions and omits internal errors", async () => {
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  const rejected = await POST(
    new NextRequest("http://localhost:3000/api/noc/alarms/1/resolve", {
      method: "POST",
      headers: { "X-NOC-Request": "1", Origin: "https://other.example" },
    }),
    context(["alarms", "1", "resolve"]),
  );
  expect(rejected.status).toBe(403);
  expect(fetch).not.toHaveBeenCalled();
  fetch.mockRejectedValue(new Error("private-upstream-secret"));
  const unavailable = await GET(
    new NextRequest("http://localhost:3000/api/noc/sites"),
    context(["sites"]),
  );
  expect(unavailable.status).toBe(502);
  expect(await unavailable.text()).not.toContain("private-upstream-secret");
});

it("accepts the configured public origin behind the internal Next.js bind address", async () => {
  const fetch = vi.fn().mockResolvedValue({
    status: 200,
    headers: new Headers({ "Set-Cookie": "noc_session=demo; HttpOnly" }),
    text: async () => '{"id":1,"username":"demo-admin","role":"admin"}',
  });
  vi.stubGlobal("fetch", fetch);
  const response = await POST(
    new NextRequest("http://0.0.0.0:3000/api/noc/auth/login", {
      method: "POST",
      headers: {
        "X-NOC-Request": "1",
        Origin: "http://localhost:3000",
      },
      body: '{"username":"demo-admin","password":"example"}',
    }),
    context(["auth", "login"]),
  );
  expect(response.status).toBe(200);
  expect(fetch).toHaveBeenCalledOnce();
  expect(response.headers.get("set-cookie")).toContain("HttpOnly");
});

it("streams only the allowlisted SSE route without buffering its body", async () => {
  const stream = new ReadableStream({
    start(controller) {
      controller.enqueue(
        new TextEncoder().encode("event: snapshot\ndata: {}\n\n"),
      );
      controller.close();
    },
  });
  const fetch = vi.fn().mockResolvedValue(
    new Response(stream, {
      headers: { "Content-Type": "text/event-stream" },
    }),
  );
  vi.stubGlobal("fetch", fetch);
  const token = "b".repeat(64);
  const request = new NextRequest("http://localhost:3000/api/noc/live", {
    headers: { Cookie: `noc_session=${token}; ignored=other` },
  });
  const response = await GET(request, context(["live"]));
  expect(response.headers.get("content-type")).toContain("text/event-stream");
  expect(response.body).not.toBe(stream);
  expect(fetch.mock.calls[0][1].signal).toBe(request.signal);
  expect(fetch.mock.calls[0][1].headers.get("cookie")).toBe(
    `noc_session=${token}`,
  );
  expect(await response.text()).toBe("event: snapshot\ndata: {}\n\n");
});

it("closes an interrupted SSE stream so EventSource can reconnect", async () => {
  const stream = new ReadableStream({
    start(controller) {
      controller.enqueue(
        new TextEncoder().encode("event: snapshot\ndata: {}\n\n"),
      );
      controller.error(new Error("upstream restarted"));
    },
  });
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(stream)));
  const response = await GET(
    new NextRequest("http://localhost:3000/api/noc/live"),
    context(["live"]),
  );
  expect(response.status).toBe(200);
  await expect(response.text()).resolves.toBe("");
});
