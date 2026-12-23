"use client";

import Link from "next/link";
import { useState } from "react";
import { Activity, RotateCcw, Zap } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Button } from "@/components/ui/button";
import { api, number, time, type Device, type Incident } from "@/lib/noc";
import { usePoll } from "./use-poll";
import { Notice, PageTitle, Panel, Status } from "./common";

export type DemoState = {
  demo_mode: boolean;
  simulator: {
    status: string;
    last_tick_at: string | null;
    automatic_incidents: boolean;
  };
  scenarios: { id: string; title: string; root: string; description: string }[];
  active_incident: (Incident & { impairment_ends_at: string }) | null;
  affected_devices: Device[];
};

export function DemoControls() {
  const { user } = useAuth();
  const state = usePoll<DemoState>("demo/status");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  async function act(scenario: string) {
    setBusy(scenario);
    setError("");
    setMessage("");
    try {
      const result = await api<DemoState>("demo/actions", undefined, {
        scenario,
      });
      setMessage(
        result.active_incident
          ? `${result.active_incident.title} is active. Open Topology or Alarms to inspect the impact.`
          : "Normal operations restored. Recovery recorded; scheduled faults remain paused.",
      );
      state.refresh();
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Action failed. Check the current incident before retrying.",
      );
      state.refresh();
    } finally {
      setBusy(null);
    }
  }
  if (user?.role !== "admin")
    return (
      <p role="alert" className="rounded-xl border bg-card p-6">
        Demo controls require Admin / Demo Operator access.
      </p>
    );
  const data = state.data;
  return (
    <div className="space-y-6">
      <PageTitle
        title="Demo incident controls"
        description="Create a synthetic incident, follow its impact, and restore network health."
        updated={state.updated}
        refresh={state.refresh}
      />
      <Notice
        loading={!data && !state.error}
        error={state.error}
        retry={state.refresh}
      />
      {error && (
        <p
          role="alert"
          className="rounded-lg border border-red-400/30 bg-red-400/5 p-4 text-sm text-red-200"
        >
          {error}
        </p>
      )}
      {message && (
        <p
          role="status"
          className="rounded-lg border border-primary/30 bg-primary/5 p-4 text-sm"
        >
          {message}
        </p>
      )}
      {data && (
        <>
          <div className="flex flex-wrap items-center justify-between gap-5 rounded-xl border bg-card p-5">
            <div className="space-y-2">
              <div className="flex items-center gap-3">
                <Activity className="size-4 text-primary" />
                <span className="font-medium">
                  {data.demo_mode
                    ? "Operator demo mode"
                    : "Scheduled simulation"}
                </span>
                <Status value={data.simulator.status} />
              </div>
              <p className="text-xs text-muted-foreground">
                {data.demo_mode
                  ? "Scheduled faults paused. Your demo mode survives service restarts."
                  : "Select Normal Operations to prepare a healthy network and pause scheduled faults."}
              </p>
              <p className="text-xs text-muted-foreground">
                Observed {time(data.simulator.last_tick_at)}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button disabled={busy !== null} onClick={() => act("normal")}>
                <Activity className="size-4" />
                Normal Operations
              </Button>
              <Button
                variant="outline"
                disabled={busy !== null}
                onClick={() => act("reset")}
              >
                <RotateCcw className="size-4" />
                Reset Environment
              </Button>
            </div>
          </div>
          <Panel
            title={
              data.active_incident
                ? "Active incident"
                : "Ready for a demonstration"
            }
          >
            <div className="space-y-3 p-5">
              {data.active_incident ? (
                <>
                  <div className="flex flex-wrap items-center gap-3">
                    <Status value={data.active_incident.severity} />
                    <h3 className="font-medium">
                      INC-{data.active_incident.id} ·{" "}
                      {data.active_incident.title}
                    </h3>
                  </div>
                  <p className="text-sm text-muted-foreground">
                    {data.active_incident.impact}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Started {time(data.active_incident.started_at)} · Automatic
                    recovery begins{" "}
                    {time(data.active_incident.impairment_ends_at)}
                  </p>
                  <p className="text-sm">
                    Use Normal Operations to recover now. Recover this incident
                    before starting another.
                  </p>
                </>
              ) : (
                <p className="text-sm text-muted-foreground">
                  No active incident. Choose a scenario below. Each action
                  updates observations, alarms, events and topology together.
                </p>
              )}
              <div className="flex gap-5 text-sm text-primary">
                <Link href="/topology">Open topology →</Link>
                <Link href="/alarms">Open alarms →</Link>
                <Link href="/">Overview →</Link>
              </div>
            </div>
          </Panel>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {data.scenarios.map((scenario) => (
              <section
                key={scenario.id}
                className="flex flex-col rounded-xl border bg-card p-5"
              >
                <div className="mb-3 flex items-center gap-2">
                  <Zap className="size-4 text-amber-300" />
                  <h2 className="font-medium">{scenario.title}</h2>
                </div>
                <p className="mb-3 text-xs font-mono text-primary">
                  {scenario.root}
                </p>
                <p className="mb-5 flex-1 text-sm leading-6 text-muted-foreground">
                  {scenario.description}
                </p>
                <Button
                  variant="outline"
                  disabled={
                    busy !== null ||
                    !!data.active_incident ||
                    data.simulator.status !== "running"
                  }
                  onClick={() => act(scenario.id)}
                >
                  {busy === scenario.id
                    ? "Applying…"
                    : `Trigger ${scenario.title}`}
                </Button>
              </section>
            ))}
          </div>
          {data.affected_devices.length > 0 && (
            <Panel title={`Affected devices · ${data.affected_devices.length}`}>
              <div className="overflow-x-auto">
                <table className="noc-table">
                  <thead>
                    <tr>
                      {[
                        "Device",
                        "Status",
                        "CPU",
                        "Latency",
                        "Packet loss",
                        "Health",
                      ].map((h) => (
                        <th key={h}>{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {data.affected_devices.map((device) => (
                      <tr key={device.id}>
                        <td>
                          <Link
                            className="font-medium text-primary"
                            href={`/devices/${device.id}`}
                          >
                            {device.hostname}
                          </Link>
                        </td>
                        <td>
                          <Status value={device.status} />
                        </td>
                        <td>{number(device.cpu_percent, "%")}</td>
                        <td>{number(device.latency_ms, " ms")}</td>
                        <td>{number(device.packet_loss_percent, "%")}</td>
                        <td>{number(device.health_score, "%")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Panel>
          )}
          <p className="text-xs text-muted-foreground">
            Normal Operations and Reset Environment both restore healthy
            observations. Historical metrics, incident records and interface
            error counters are retained.
          </p>
        </>
      )}
    </div>
  );
}
