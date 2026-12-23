import type { NextRequest } from "next/server";

export const dynamic = "force-dynamic";
const readable =
  /^(auth\/me|network\/summary|sites|devices|devices\/[1-9]\d*(\/(interfaces|metrics))?|alarms|events|incidents|performance|topology|simulator\/status|demo\/status|reports\/management-24h|live)$/;
const writable =
  /^(auth\/(login|logout)|alarms\/[1-9]\d*\/(acknowledge|resolve)|demo\/actions|assistant\/query)$/;

async function proxy(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> },
) {
  const { path } = await context.params;
  const route = path.join("/");
  const post = request.method === "POST";
  const streaming = route === "live" && !post;
  if (!(post ? writable : readable).test(route))
    return Response.json({ detail: "Endpoint not found" }, { status: 404 });
  const origin = request.headers.get("origin");
  const configuredOrigin = new URL(
    process.env.FRONTEND_ORIGIN ?? "http://localhost:3000",
  );
  const allowedOrigins = [configuredOrigin.origin];
  if (configuredOrigin.hostname === "localhost") {
    configuredOrigin.hostname = "127.0.0.1";
    allowedOrigins.push(configuredOrigin.origin);
  }
  if (post && request.headers.get("x-noc-request") !== "1") {
    return Response.json({ detail: "Request marker missing" }, { status: 403 });
  }
  if (post && origin && !allowedOrigins.includes(origin)) {
    return Response.json(
      { detail: "Request origin mismatch" },
      { status: 403 },
    );
  }
  if (
    post &&
    !origin &&
    request.headers.get("sec-fetch-site") === "cross-site"
  ) {
    return Response.json(
      { detail: "Cross-site request rejected" },
      { status: 403 },
    );
  }
  const headers = new Headers({ "Content-Type": "application/json" });
  const token = request.cookies.get("noc_session")?.value;
  if (token && /^[a-f0-9]{64}$/.test(token))
    headers.set("Cookie", `noc_session=${token}`);
  if (post) headers.set("X-NOC-Request", "1");
  try {
    const body = post ? await request.text() : undefined;
    if (body && body.length > 2048)
      return Response.json({ detail: "Request too large" }, { status: 413 });
    const url = new URL(
      `/api/v1/${route}`,
      process.env.BACKEND_INTERNAL_URL ?? "http://127.0.0.1:8000",
    );
    url.search = request.nextUrl.search;
    const upstream = await fetch(url, {
      method: request.method,
      headers,
      body,
      cache: "no-store",
      redirect: "error",
      signal: streaming ? request.signal : AbortSignal.timeout(10000),
    });
    if (streaming && upstream.ok && upstream.body) {
      const reader = upstream.body.getReader();
      const safeStream = new ReadableStream<Uint8Array>({
        async pull(controller) {
          try {
            const { done, value } = await reader.read();
            if (done) controller.close();
            else controller.enqueue(value);
          } catch {
            // An API restart closes this connection; EventSource resubscribes.
            controller.close();
          }
        },
        async cancel() {
          try {
            await reader.cancel();
          } catch {
            // The upstream may already be gone.
          }
        },
      });
      return new Response(safeStream, {
        status: 200,
        headers: {
          "Cache-Control": "no-cache, no-transform",
          "Content-Type": "text/event-stream; charset=utf-8",
          "X-Accel-Buffering": "no",
        },
      });
    }
    const responseHeaders = new Headers({
      "Cache-Control": "no-store",
      "Content-Type": "application/json",
    });
    const cookie = upstream.headers.get("set-cookie");
    if (cookie) responseHeaders.set("Set-Cookie", cookie);
    const retry = upstream.headers.get("retry-after");
    if (retry) responseHeaders.set("Retry-After", retry);
    return new Response(
      upstream.status === 204 ? null : await upstream.text(),
      { status: upstream.status, headers: responseHeaders },
    );
  } catch {
    return Response.json(
      { detail: "Monitoring API unavailable. Check System status and retry." },
      { status: 502 },
    );
  }
}
export const GET = proxy;
export const POST = proxy;
