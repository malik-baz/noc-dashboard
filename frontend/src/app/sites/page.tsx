"use client";
import Link from "next/link";
import { MapPin, ArrowUpRight } from "lucide-react";
import { type Site, number } from "@/lib/noc";
import { usePoll } from "@/components/noc/use-poll";
import {
  Empty,
  Health,
  Notice,
  PageTitle,
  Status,
} from "@/components/noc/common";
export default function Sites() {
  const data = usePoll<Site[]>("sites");
  return (
    <>
      <PageTitle
        title="Site operations"
        description="Health and connectivity across four fictional locations."
        updated={data.updated}
        refresh={data.refresh}
      />
      <Notice
        error={data.error}
        loading={!data.data && !data.error}
        retry={data.refresh}
      />
      <div className="grid gap-5 lg:grid-cols-2">
        {data.data?.map((s) => (
          <section key={s.id} className="rounded-xl border bg-card p-6">
            <div className="flex items-start justify-between gap-3">
              <span className="rounded-lg border bg-muted p-3">
                <MapPin className="size-5 text-primary" />
              </span>
              <Status
                value={
                  s.health_score == null
                    ? "unknown"
                    : s.devices_down
                      ? "critical"
                      : s.devices_degraded
                        ? "degraded"
                        : "healthy"
                }
              />
            </div>
            <Link
              href={`/devices?site_id=${s.id}`}
              className="mt-5 flex items-center justify-between text-lg font-semibold hover:text-primary"
            >
              {s.name}
              <ArrowUpRight className="size-4 text-primary" />
            </Link>
            <p className="mt-2 text-xs leading-5 text-muted-foreground">
              {s.description}
            </p>
            <div className="my-5">
              <Health value={s.health_score} />
            </div>
            <dl className="grid grid-cols-3 gap-x-3 gap-y-5 border-t pt-5">
              {[
                ["Devices", s.devices],
                ["Down", s.devices_down],
                ["Degraded", s.devices_degraded],
                ["Active alarms", s.active_alarms],
                ["Latency", number(s.average_latency_ms, " ms")],
                ["Packet loss", number(s.packet_loss_percent, "%", 2)],
              ].map(([k, v]) => (
                <div key={k}>
                  <dt className="text-xs text-muted-foreground">{k}</dt>
                  <dd className="mt-2 text-lg font-medium tabular-nums">{v}</dd>
                </div>
              ))}
            </dl>
            <div className="mt-5 flex gap-5 text-xs text-primary">
              <Link href={`/devices?site_id=${s.id}`}>View devices →</Link>
              <Link href={`/alarms?site_id=${s.id}`}>View alarms →</Link>
              <Link href={`/performance?site_id=${s.id}`}>Performance →</Link>
            </div>
          </section>
        ))}
      </div>
      {data.data?.length === 0 && <Empty>No sites have been seeded.</Empty>}
    </>
  );
}
