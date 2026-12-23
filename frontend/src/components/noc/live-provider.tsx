"use client";
import { createContext, useContext, useEffect, useState } from "react";

type LiveStatus = "connecting" | "live" | "reconnecting" | "fallback";
const LiveContext = createContext<{ revision: number; status: LiveStatus }>({
  revision: 0,
  status: "fallback",
});
export const useLive = () => useContext(LiveContext);

export function LiveProvider({
  active,
  onExpired,
  children,
}: {
  active: boolean;
  onExpired: () => void;
  children: React.ReactNode;
}) {
  const [revision, setRevision] = useState(0);
  const [status, setStatus] = useState<LiveStatus>("connecting");
  useEffect(() => {
    if (!active) return;
    let source: EventSource | null = null;
    let lastMessage = Date.now();
    let closed = false;
    function connect() {
      source?.close();
      source = new EventSource("/api/noc/live", { withCredentials: true });
      lastMessage = Date.now();
      source.onopen = () => setStatus("live");
      for (const name of ["snapshot", "change"]) {
        source.addEventListener(name, () => {
          lastMessage = Date.now();
          setStatus("live");
          setRevision((value) => value + 1);
        });
      }
      source.addEventListener("heartbeat", () => {
        lastMessage = Date.now();
        setStatus("live");
      });
      source.addEventListener("auth_expired", () => {
        source?.close();
        closed = true;
        onExpired();
      });
      source.onerror = () => {
        if (closed) return;
        setStatus("reconnecting");
      };
    }
    connect();
    const watchdog = setInterval(() => {
      if (Date.now() - lastMessage > 35000) {
        setStatus("reconnecting");
        connect();
      }
    }, 5000);
    return () => {
      closed = true;
      clearInterval(watchdog);
      source?.close();
    };
  }, [active, onExpired]);
  return (
    <LiveContext.Provider
      value={{ revision, status: active ? status : "fallback" }}
    >
      {children}
    </LiveContext.Provider>
  );
}
