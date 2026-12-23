import { act, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { LiveProvider, useLive } from "./live-provider";

class FakeEventSource {
  static instances: FakeEventSource[] = [];
  onopen: (() => void) | null = null;
  onerror: (() => void) | null = null;
  closed = false;
  listeners = new Map<string, Array<() => void>>();
  constructor(
    public url: string,
    public options: EventSourceInit,
  ) {
    FakeEventSource.instances.push(this);
  }
  addEventListener(name: string, listener: () => void) {
    this.listeners.set(name, [...(this.listeners.get(name) || []), listener]);
  }
  emit(name: string) {
    this.listeners.get(name)?.forEach((listener) => listener());
  }
  close() {
    this.closed = true;
  }
}

function Probe() {
  const live = useLive();
  return <div>{`${live.status}:${live.revision}`}</div>;
}

afterEach(() => {
  vi.unstubAllGlobals();
  FakeEventSource.instances = [];
});

it("uses one SSE connection, invalidates on snapshot/change, and closes on logout", () => {
  vi.stubGlobal("EventSource", FakeEventSource);
  const expired = vi.fn();
  const view = render(
    <LiveProvider active onExpired={expired}>
      <Probe />
    </LiveProvider>,
  );
  const source = FakeEventSource.instances[0];
  expect(source.url).toBe("/api/noc/live");
  expect(source.options.withCredentials).toBe(true);
  act(() => source.onopen?.());
  expect(screen.getByText("live:0")).toBeInTheDocument();
  act(() => source.emit("snapshot"));
  act(() => source.emit("change"));
  expect(screen.getByText("live:2")).toBeInTheDocument();
  act(() => source.onerror?.());
  expect(screen.getByText("reconnecting:2")).toBeInTheDocument();
  act(() => source.emit("heartbeat"));
  expect(screen.getByText("live:2")).toBeInTheDocument();
  act(() => source.emit("auth_expired"));
  expect(source.closed).toBe(true);
  expect(expired).toHaveBeenCalledOnce();
  view.unmount();
});
