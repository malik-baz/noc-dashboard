import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { ManagementReport as Report } from "@/lib/noc";
import { ManagementReport } from "./management-report";
import { usePoll } from "./use-poll";

vi.mock("./use-poll", () => ({ usePoll: vi.fn() }));

const report: Report = {
  title: "Management Report — Last 24 Hours",
  period_label: "Last 24 Hours",
  period_start: "2026-09-14T12:00:00Z",
  cutoff: "2026-09-15T12:00:00Z",
  evidence_start: "2026-09-14T12:00:00Z",
  executive_summary:
    "Observed availability was 99.9%. A WAN incident is active.",
  kpis: {
    availability_percent: 99.9,
    total_devices: 64,
    healthy_devices: 48,
    degraded_devices: 15,
    down_devices: 1,
    total_incidents: 1,
    critical_incidents: 1,
    active_alarms: 31,
    mttr_minutes: null,
    average_latency_ms: 42,
    average_packet_loss_percent: 1.2,
  },
  major_incidents: [
    {
      id: 1,
      name: "Demo WAN Outage",
      severity: "critical",
      status: "active",
      sites: ["Riyadh HQ"],
      affected_device_count: 16,
      started_at: "2026-09-15T11:55:00Z",
      resolved_at: null,
      duration_minutes: 5,
    },
  ],
  sites_requiring_attention: [
    {
      id: 1,
      name: "Riyadh HQ",
      health_score: 65,
      devices_down: 1,
      devices_degraded: 15,
      active_alarms: 31,
      significant_incidents: 1,
    },
  ],
  recommendations: [
    "Review WAN resilience and recovery evidence for Riyadh HQ.",
  ],
  unavailable_kpis: ["MTTR"],
  methodology_note: "Calculated deterministically from retained history.",
};

it("renders verified KPIs, incident scope, recommendations, and print action", () => {
  vi.mocked(usePoll).mockReturnValue({
    path: "reports/management-24h",
    data: report,
    updated: new Date(),
    refresh: vi.fn(),
  });
  const print = vi.spyOn(window, "print").mockImplementation(() => undefined);
  render(<ManagementReport />);
  expect(
    screen.getByText(
      "Observed availability was 99.9%. A WAN incident is active.",
    ),
  ).toBeInTheDocument();
  expect(screen.getByText("Demo WAN Outage")).toBeInTheDocument();
  expect(screen.getAllByText("Riyadh HQ")).toHaveLength(2);
  expect(screen.getByText("Unavailable: MTTR")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Print / Save as PDF" }));
  expect(print).toHaveBeenCalledOnce();
});
