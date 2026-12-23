import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { useSearchParams } from "next/navigation";
import { api } from "@/lib/noc";
import { Assistant, type AssistantResult } from "./assistant";

vi.mock("next/navigation", () => ({ useSearchParams: vi.fn() }));
vi.mock("@/lib/noc", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/noc")>()),
  api: vi.fn(),
}));

const result: AssistantResult = {
  session_id: 1,
  answer: "A critical WAN outage affects Riyadh HQ.",
  route: "mixed",
  mode: "local_grounded",
  tools: [{ name: "get_incident_summary", arguments: {} }],
  sources: [
    {
      document_id: 1,
      title: "Synthetic WAN Outage Troubleshooting",
      section: "Investigation",
      score: 0.91,
      content: "Check edge paths.",
    },
  ],
};

beforeEach(() => {
  vi.mocked(useSearchParams).mockReturnValue(
    new URLSearchParams("from=/topology") as ReturnType<typeof useSearchParams>,
  );
  vi.mocked(api).mockResolvedValue(result);
});

it("sends dashboard context and displays tool and runbook grounding", async () => {
  render(<Assistant />);
  fireEvent.click(screen.getByRole("button", { name: "Ask" }));
  await waitFor(() =>
    expect(api).toHaveBeenCalledWith(
      "assistant/query",
      undefined,
      expect.objectContaining({
        question: "What happened?",
        context: expect.objectContaining({ page: "/topology" }),
      }),
    ),
  );
  expect(await screen.findByText(/critical WAN outage/)).toBeInTheDocument();
  expect(screen.getByText(/get_incident_summary/)).toBeInTheDocument();
  expect(
    screen.getByText(/Synthetic WAN Outage Troubleshooting/),
  ).toBeInTheDocument();
});

it("supports the required example prompts", () => {
  render(<Assistant />);
  fireEvent.click(
    screen.getByRole("button", { name: "How do I troubleshoot high CPU?" }),
  );
  expect(screen.getByLabelText("Ask the NOC assistant")).toHaveValue(
    "How do I troubleshoot high CPU?",
  );
});
