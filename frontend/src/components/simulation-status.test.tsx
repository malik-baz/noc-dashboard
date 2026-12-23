import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { SimulationStatus } from "./simulation-status";
import { networkReport } from "@/test/fixtures";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});
const response = (data = networkReport) => ({
  ok: true,
  json: async () => data,
});

it("shows API-backed inventory, metrics, alarm count and events", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response()));
  render(<SimulationStatus />);
  expect(await screen.findByText("Collecting")).toBeInTheDocument();
  expect(screen.getByText("64")).toBeInTheDocument();
  expect(screen.getByText("232 interfaces")).toBeInTheDocument();
  expect(screen.getByText("42.3%")).toBeInTheDocument();
  expect(screen.getByText("1 active alarms")).toBeInTheDocument();
  expect(screen.getByText("CORE-SW-01: high CPU at 85%.")).toBeInTheDocument();
});

it("labels stopped telemetry as stale and retains the recorded device states", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      response({
        ...networkReport,
        simulator: { ...networkReport.simulator, status: "stale" },
      }),
    ),
  );
  render(<SimulationStatus />);
  expect(await screen.findByText("Simulator stale")).toBeInTheDocument();
  expect(
    screen.getByText(/These are the last recorded device states/),
  ).toBeInTheDocument();
  expect(screen.queryByText("Collecting")).not.toBeInTheDocument();
  expect(screen.getByText("63")).toBeInTheDocument();
});

it("clears observations after a failed refresh and recovers on retry", async () => {
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(response())
    .mockRejectedValueOnce(new Error("Offline"))
    .mockResolvedValue(response());
  vi.stubGlobal("fetch", fetch);
  render(<SimulationStatus />);
  await screen.findByText("Collecting");
  fireEvent.click(
    screen.getByRole("button", { name: "Refresh network observations" }),
  );
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "observations are unavailable",
  );
  expect(screen.queryByText("42.3%")).not.toBeInTheDocument();
  fireEvent.click(
    screen.getByRole("button", { name: "Refresh network observations" }),
  );
  expect(await screen.findByText("Collecting")).toBeInTheDocument();
  await waitFor(() =>
    expect(screen.queryByRole("alert")).not.toBeInTheDocument(),
  );
});

it("shows an explicit first-observation state without inventing metrics", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      response({
        ...networkReport,
        observed_at: null,
        average_cpu: null,
        network_health: null,
        simulator: {
          ...networkReport.simulator,
          status: "waiting",
          sequence: 0,
        },
        recent_events: [],
      } as unknown as typeof networkReport),
    ),
  );
  render(<SimulationStatus />);
  expect(
    await screen.findByText(/Waiting for the first simulator observation/),
  ).toBeInTheDocument();
  expect(screen.getByText("No events recorded yet.")).toBeInTheDocument();
  expect(screen.queryByText("42.3%")).not.toBeInTheDocument();
});

it("refreshes automatically and stops polling after unmount", async () => {
  vi.useFakeTimers();
  const fetch = vi.fn().mockResolvedValue(response());
  vi.stubGlobal("fetch", fetch);
  const { unmount } = render(<SimulationStatus />);
  await act(async () => {
    await vi.advanceTimersByTimeAsync(0);
  });
  expect(fetch).toHaveBeenCalledTimes(1);
  await act(async () => {
    await vi.advanceTimersByTimeAsync(5_000);
  });
  expect(fetch).toHaveBeenCalledTimes(2);
  unmount();
  await vi.advanceTimersByTimeAsync(10_000);
  expect(fetch).toHaveBeenCalledTimes(2);
});
