import { networkSchema } from "@/lib/network";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

export async function GET(request?: Request) {
  try {
    const base = process.env.BACKEND_INTERNAL_URL ?? "http://127.0.0.1:8000";
    const upstream = await fetch(new URL("/api/v1/network/summary", base), {
      cache: "no-store",
      headers: {
        Cookie:
          request?.headers
            .get("cookie")
            ?.match(/(?:^|;\s*)(noc_session=[a-f0-9]{64})(?:;|$)/)?.[1] ?? "",
      },
      signal: AbortSignal.timeout(8_000),
    });
    if (upstream.status === 401)
      return Response.json({ detail: "Sign in to continue" }, { status: 401 });
    if (upstream.status !== 200) throw new Error("Network summary unavailable");
    const data = networkSchema.parse(await upstream.json());
    return Response.json(data, { headers: { "Cache-Control": "no-store" } });
  } catch {
    return Response.json(
      {
        detail:
          "Network observations are unavailable. Check the backend and simulator.",
      },
      { status: 502, headers: { "Cache-Control": "no-store" } },
    );
  }
}
