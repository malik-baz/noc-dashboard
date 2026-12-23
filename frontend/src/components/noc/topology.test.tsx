import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { Topology as TopologyData } from "@/lib/noc";
import { usePoll } from "./use-poll";
import { Topology } from "./topology";

vi.mock("./use-poll", () => ({ usePoll: vi.fn() }));

const topology: TopologyData = {
  observed_at: "2026-09-15T00:00:00Z",
  sites: [
    {
      id: 1,
      name: "Riyadh HQ",
      code: "RUH",
      description: "Synthetic",
      devices: 2,
      devices_down: 1,
      devices_degraded: 0,
      active_alarms: 1,
      health_score: 50,
      average_latency_ms: 10,
      packet_loss_percent: 0.2,
    },
  ],
  nodes: [
    {
      id: 1,
      hostname: "EDGE-RTR-RUH-01",
      device_type: "router",
      site_id: 1,
      status: "up",
      health_score: 99,
    },
    {
      id: 2,
      hostname: "CORE-SW-TEST-01",
      device_type: "switch",
      site_id: 1,
      status: "down",
      health_score: 0,
    },
  ],
  links: [
    {
      id: 1,
      source_device_id: 1,
      target_device_id: 2,
      link_type: "uplink",
      description: "Synthetic uplink",
    },
  ],
};

it("renders status-aware stored links and device-detail links", () => {
  vi.mocked(usePoll).mockReturnValue({
    data: topology,
    updated: new Date(),
    refresh: vi.fn(),
    path: "topology",
  });
  render(<Topology />);
  expect(
    screen.getByRole("group", { name: /2 devices and 1 connections/ }),
  ).toBeInTheDocument();
  expect(
    screen.getByRole("link", { name: /CORE-SW-TEST-01.*down/ }),
  ).toHaveAttribute("href", "/devices/2");
  expect(screen.getByText(/2 nodes · 1 visible link/)).toBeInTheDocument();
  fireEvent.change(screen.getByPlaceholderText("Hostname"), {
    target: { value: "edge" },
  });
  expect(screen.getByText(/1 nodes · 0 visible links/)).toBeInTheDocument();
});
