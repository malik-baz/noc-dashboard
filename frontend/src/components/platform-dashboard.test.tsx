import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PlatformDashboard } from "@/components/platform-dashboard";
import { readyReport } from "@/test/fixtures";

vi.mock("@/components/simulation-status", () => ({
  SimulationStatus: () => <div>Network simulator</div>,
}));

afterEach(() => vi.unstubAllGlobals());

describe("Platform dashboard", () => {
  it("renders verified service health alongside the network status panel", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({ status: 200, json: async () => readyReport }),
    );
    render(<PlatformDashboard />);
    expect(await screen.findByText("Platform ready")).toBeInTheDocument();
    expect(
      screen.getByText(/5 of 5 service checks passing/),
    ).toBeInTheDocument();
    expect(screen.getByText("Network simulator")).toBeInTheDocument();
  });

  it("shows dependency degradation returned with HTTP 503", async () => {
    const report = {
      ...readyReport,
      status: "degraded",
      checks: {
        ...readyReport.checks,
        redis: { status: "unhealthy", detail: "Cache unavailable" },
      },
    };
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({ status: 503, json: async () => report }),
    );
    render(<PlatformDashboard />);
    expect(
      await screen.findByText("Platform needs attention"),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/4 of 5 service checks passing/),
    ).toBeInTheDocument();
    expect(screen.getByText("Cache unavailable")).toBeInTheDocument();
  });

  it("clears stale healthy results on a failed refresh and recovers on retry", async () => {
    const fetch = vi
      .fn()
      .mockResolvedValueOnce({ status: 200, json: async () => readyReport })
      .mockRejectedValueOnce(new Error("Offline"))
      .mockResolvedValue({ status: 200, json: async () => readyReport });
    vi.stubGlobal("fetch", fetch);
    render(<PlatformDashboard />);
    await screen.findByText("Platform ready");
    fireEvent.click(screen.getByRole("button", { name: "Refresh status" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The API could not be reached",
    );
    expect(screen.queryByText("Platform ready")).not.toBeInTheDocument();
    expect(
      screen.queryByText(/5 of 5 service checks passing/),
    ).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Retry connection" }));
    await waitFor(() =>
      expect(screen.queryByRole("alert")).not.toBeInTheDocument(),
    );
    expect(screen.getByText("Platform ready")).toBeInTheDocument();
  });

  it("rejects a malformed health payload instead of displaying it as healthy", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        status: 200,
        json: async () => ({ status: "ready" }),
      }),
    );
    render(<PlatformDashboard />);
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.queryByText("Platform ready")).not.toBeInTheDocument();
  });

  it("shows only system information on the status route", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({ status: 200, json: async () => readyReport }),
    );
    render(<PlatformDashboard systemOnly />);
    expect(await screen.findByText("Platform ready")).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { level: 1, name: "System status" }),
    ).toBeInTheDocument();
    expect(screen.queryByText("Network simulator")).not.toBeInTheDocument();
  });
});
