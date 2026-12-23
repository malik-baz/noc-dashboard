import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { useAuth } from "@/components/auth-provider";
import { api } from "@/lib/noc";
import { usePoll } from "./use-poll";
import { DemoControls, type DemoState } from "./demo-controls";

vi.mock("@/components/auth-provider", () => ({ useAuth: vi.fn() }));
vi.mock("./use-poll", () => ({ usePoll: vi.fn() }));
vi.mock("@/lib/noc", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/noc")>()),
  api: vi.fn(),
}));
const state: DemoState = {
  demo_mode: true,
  simulator: {
    status: "running",
    last_tick_at: "2026-09-15T00:00:00Z",
    automatic_incidents: false,
  },
  scenarios: [
    {
      id: "wan_outage",
      title: "WAN Outage",
      root: "EDGE-RTR-RUH-01",
      description: "Primary WAN fails.",
    },
  ],
  active_incident: null,
  affected_devices: [],
};
beforeEach(() => {
  vi.mocked(useAuth).mockReturnValue({
    user: { id: 1, username: "operator", role: "admin" },
    setUser: vi.fn(),
  });
  vi.mocked(usePoll).mockReturnValue({
    path: "demo/status",
    data: state,
    refresh: vi.fn(),
  });
  vi.mocked(api).mockResolvedValue(state);
});
it("posts only the chosen scenario and supports recovery", async () => {
  render(<DemoControls />);
  fireEvent.click(screen.getByRole("button", { name: "Trigger WAN Outage" }));
  await waitFor(() =>
    expect(api).toHaveBeenCalledWith("demo/actions", undefined, {
      scenario: "wan_outage",
    }),
  );
  await screen.findByRole("status");
  fireEvent.click(screen.getByRole("button", { name: "Normal Operations" }));
  await waitFor(() =>
    expect(api).toHaveBeenCalledWith("demo/actions", undefined, {
      scenario: "normal",
    }),
  );
});
it("hides controls from read-only users", () => {
  vi.mocked(useAuth).mockReturnValue({
    user: { id: 2, username: "viewer", role: "readonly" },
    setUser: vi.fn(),
  });
  render(<DemoControls />);
  expect(
    screen.queryByRole("button", { name: "Trigger WAN Outage" }),
  ).not.toBeInTheDocument();
  expect(screen.getByRole("alert")).toHaveTextContent("Admin / Demo Operator");
});
it("surfaces action errors and allows recovery retry", async () => {
  vi.mocked(api).mockRejectedValueOnce(
    new Error("Recover the active incident first"),
  );
  render(<DemoControls />);
  fireEvent.click(screen.getByRole("button", { name: "Trigger WAN Outage" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Recover the active incident first",
  );
  expect(
    screen.getByRole("button", { name: "Reset Environment" }),
  ).toBeEnabled();
});
