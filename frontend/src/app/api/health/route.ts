import { readinessSchema } from "@/lib/health";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

export async function GET() {
  try {
    // Fixed endpoint only: no user-controlled URLs, headers, or credentials forwarded.
    const base = process.env.BACKEND_INTERNAL_URL ?? "http://127.0.0.1:8000";
    const upstream = await fetch(new URL("/health/ready", base), {
      cache: "no-store",
      signal: AbortSignal.timeout(10_000),
    });
    if (upstream.status !== 200 && upstream.status !== 503)
      throw new Error("Unexpected status");
    const data = readinessSchema.parse(await upstream.json());
    return Response.json(data, {
      status: data.status === "ready" ? 200 : 503,
      headers: { "Cache-Control": "no-store" },
    });
  } catch {
    return Response.json(
      {
        detail:
          "The API could not be reached. Check the backend service and try again.",
      },
      {
        status: 502,
        headers: { "Cache-Control": "no-store" },
      },
    );
  }
}
