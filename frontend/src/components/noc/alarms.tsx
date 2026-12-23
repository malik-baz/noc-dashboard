"use client";
import Link from "next/link";
import { useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useAuth } from "@/components/auth-provider";
import { Button } from "@/components/ui/button";
import { api, query, time, type Alarm, type Page, type Site } from "@/lib/noc";
import { usePoll } from "./use-poll";
import {
  Empty,
  Notice,
  PageTitle,
  Pager,
  Panel,
  Select,
  Status,
} from "./common";
export function AlarmTable({
  items,
  refresh,
}: {
  items: Alarm[];
  refresh: () => void;
}) {
  const { user } = useAuth();
  const [busy, setBusy] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [closing, setClosing] = useState<number | null>(null);
  async function act(id: number, action: string) {
    setBusy(id);
    setError("");
    try {
      await api(`alarms/${id}/${action}`, undefined, {});
      setClosing(null);
      refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Action failed");
    } finally {
      setBusy(null);
    }
  }
  return (
    <>
      {error && (
        <p className="p-4 text-sm text-red-300" role="alert">
          {error}
        </p>
      )}
      {closing != null && (
        <div
          className="flex flex-wrap items-center gap-3 border-b border-amber-400/30 bg-amber-400/5 p-4 text-sm"
          role="alert"
        >
          <p className="flex-1">
            Close alarm #{closing}? This only closes the alarm record. A
            persistent fault will raise a new alarm on the next simulator tick.
          </p>
          <Button
            size="sm"
            disabled={busy != null}
            onClick={() => act(closing, "resolve")}
          >
            Confirm closure
          </Button>
          <Button size="sm" variant="outline" onClick={() => setClosing(null)}>
            Cancel
          </Button>
        </div>
      )}
      {items.length ? (
        <div className="overflow-x-auto">
          <table className="noc-table">
            <thead>
              <tr>
                {[
                  "Severity",
                  "Device / site",
                  "Alarm",
                  "First seen",
                  "Updated",
                  "Status",
                  "Acknowledgment",
                  ...(user?.role === "admin" ? ["Actions"] : []),
                ].map((h) => (
                  <th key={h}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {items.map((a) => (
                <tr key={a.id}>
                  <td>
                    <Status value={a.severity} />
                  </td>
                  <td>
                    <Link
                      href={`/devices/${a.device_id}`}
                      className="font-semibold"
                    >
                      {a.device_name || `Device ${a.device_id}`}
                    </Link>
                    <p className="mt-1 text-[10px] text-muted-foreground">
                      {a.site_name || "Site not recorded"}
                    </p>
                  </td>
                  <td className="min-w-60 max-w-96 whitespace-normal">
                    <p className="mb-1 font-medium">
                      {a.alarm_type.replaceAll("_", " ")}
                    </p>
                    <p className="text-muted-foreground">{a.message}</p>
                    <p className="mt-1 text-[10px] text-muted-foreground">
                      #{a.id} · {a.category}
                    </p>
                  </td>
                  <td>{time(a.first_seen)}</td>
                  <td>{time(a.last_updated)}</td>
                  <td>
                    <Status value={a.status} />
                    {a.resolved_at && (
                      <span className="mt-1 block text-[10px]">
                        {time(a.resolved_at)}
                      </span>
                    )}
                  </td>
                  <td>
                    {a.acknowledged ? (
                      <>
                        <span className="text-primary">Acknowledged</span>
                        <span className="mt-1 block text-[10px] text-muted-foreground">
                          {a.acknowledged_by}
                        </span>
                      </>
                    ) : (
                      <span className="text-muted-foreground">
                        Unacknowledged
                      </span>
                    )}
                  </td>
                  {user?.role === "admin" && (
                    <td>
                      <div className="flex gap-2">
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={
                            a.status !== "active" ||
                            a.acknowledged ||
                            busy != null
                          }
                          onClick={() => act(a.id, "acknowledge")}
                        >
                          Acknowledge
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          disabled={a.status !== "active" || busy != null}
                          onClick={() => setClosing(a.id)}
                        >
                          Resolve
                        </Button>
                      </div>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <Empty>No alarms match this view.</Empty>
      )}
    </>
  );
}
export function Alarms() {
  const params = useSearchParams();
  const router = useRouter();
  const { user } = useAuth();
  const filters = {
    severity: params.get("severity") || "",
    status: params.get("status") || "active",
    site_id: params.get("site_id") || "",
    search: params.get("search") || "",
    acknowledged: params.get("acknowledged") || "",
    sort_by: params.get("sort_by") || "severity",
    order: params.get("order") || "desc",
    offset: params.get("offset") || "0",
  };
  const data = usePoll<Page<Alarm>>(
    `alarms?${query({ ...filters, limit: 20 })}`,
  );
  const sites = usePoll<Site[]>("sites", 15000);
  function change(k: string, v: string) {
    router.replace(
      `/alarms?${query({ ...filters, offset: k === "offset" ? v : "0", [k]: v })}`,
      { scroll: false },
    );
  }
  return (
    <>
      <PageTitle
        title="Alarm console"
        description="Triage active conditions and review the alarm audit trail."
        updated={data.updated}
        refresh={data.refresh}
      />
      {user?.role === "readonly" && (
        <p className="mb-5 rounded-lg border bg-card p-3 text-xs text-muted-foreground">
          Read-only access · Alarm acknowledgment and resolution require an
          Admin / Demo Operator.
        </p>
      )}
      <div className="mb-5 flex flex-wrap items-end gap-3">
        <label className="flex flex-1 flex-col gap-1.5 text-xs text-muted-foreground">
          Search alarms
          <input
            className="noc-input min-w-44"
            value={filters.search}
            onChange={(e) => change("search", e.target.value)}
            maxLength={80}
            placeholder="Device or alarm message"
          />
        </label>
        <Select
          label="Severity"
          value={filters.severity}
          onChange={(v) => change("severity", v)}
          options={[
            ["", "All severities"],
            ...["critical", "major", "warning", "info"].map(
              (v) => [v, v] as [string, string],
            ),
          ]}
        />
        <Select
          label="Status"
          value={filters.status}
          onChange={(v) => change("status", v)}
          options={[
            ["active", "Active"],
            ["resolved", "Resolved"],
            ["all", "All statuses"],
          ]}
        />
        <Select
          label="Site"
          value={filters.site_id}
          onChange={(v) => change("site_id", v)}
          options={[
            ["", "All sites"],
            ...(sites.data || []).map(
              (s) => [String(s.id), s.name] as [string, string],
            ),
          ]}
        />
        <Select
          label="Acknowledgment"
          value={filters.acknowledged}
          onChange={(v) => change("acknowledged", v)}
          options={[
            ["", "All"],
            ["false", "Unacknowledged"],
            ["true", "Acknowledged"],
          ]}
        />
        <Select
          label="Sort by"
          value={filters.sort_by}
          onChange={(v) => change("sort_by", v)}
          options={[
            ["severity", "Severity"],
            ["first_seen", "First seen"],
            ["last_updated", "Updated"],
            ["device", "Device"],
          ]}
        />
        <Select
          label="Order"
          value={filters.order}
          onChange={(v) => change("order", v)}
          options={[
            ["desc", "Descending"],
            ["asc", "Ascending"],
          ]}
        />
        <Link className="pb-2 text-xs text-primary" href="/alarms">
          Clear filters
        </Link>
      </div>
      <Notice
        error={data.error || sites.error}
        loading={!data.data && !data.error}
        retry={() => {
          data.refresh();
          sites.refresh();
        }}
      />
      {data.data && (
        <Panel title={`Alarm records · ${data.data.total}`}>
          <AlarmTable items={data.data.items} refresh={data.refresh} />
          <Pager
            total={data.data.total}
            offset={data.data.offset}
            setOffset={(v) => change("offset", String(v))}
          />
        </Panel>
      )}
    </>
  );
}
