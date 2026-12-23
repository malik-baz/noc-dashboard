import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { useAuth } from "@/components/auth-provider";
import type { Alarm } from "@/lib/noc";
import { AlarmTable } from "./alarms";

vi.mock("@/components/auth-provider", () => ({ useAuth: vi.fn() }));

const alarm: Alarm = {
  id: 42,
  device_id: 1,
  device_name: "EDGE-RTR-RUH-01",
  site_name: "Riyadh HQ",
  severity: "major",
  category: "resource",
  alarm_type: "high_cpu",
  message: "Synthetic CPU pressure",
  first_seen: "2026-09-14T12:00:00Z",
  last_updated: "2026-09-14T12:00:00Z",
  resolved_at: null,
  resolution_source: null,
  status: "active",
  acknowledged: false,
  acknowledged_by: null,
};

afterEach(() => vi.unstubAllGlobals());

it("shows the alarm but no operator controls to a read-only user", () => {
  vi.mocked(useAuth).mockReturnValue({
    user: { id: 2, username: "demo-viewer", role: "readonly" },
    setUser: vi.fn(),
  });
  render(<AlarmTable items={[alarm]} refresh={vi.fn()} />);
  expect(screen.getByText("Synthetic CPU pressure")).toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: "Acknowledge" }),
  ).not.toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: "Resolve" }),
  ).not.toBeInTheDocument();
});

it("requires a second step before an admin closes an alarm", async () => {
  vi.mocked(useAuth).mockReturnValue({
    user: { id: 1, username: "demo-admin", role: "admin" },
    setUser: vi.fn(),
  });
  const fetch = vi.fn().mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => ({ ...alarm, status: "resolved" }),
  });
  vi.stubGlobal("fetch", fetch);
  const refresh = vi.fn();
  render(<AlarmTable items={[alarm]} refresh={refresh} />);
  fireEvent.click(screen.getByRole("button", { name: "Resolve" }));
  expect(
    screen.getByText(/persistent fault will raise a new alarm/),
  ).toBeInTheDocument();
  expect(fetch).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Confirm closure" }));
  await waitFor(() => expect(refresh).toHaveBeenCalledOnce());
  expect(fetch.mock.calls[0][0]).toBe("/api/noc/alarms/42/resolve");
  expect(fetch.mock.calls[0][1].headers["X-NOC-Request"]).toBe("1");
});
