"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/noc";
import { useLive } from "./live-provider";
export function usePoll<T>(path: string, interval = 5000) {
  const live = useLive();
  const [state, setState] = useState<{
    path: string;
    data?: T;
    error?: string;
    updated?: Date;
  }>({ path });
  const [retry, setRetry] = useState(0);
  const router = useRouter();
  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function load() {
      try {
        const data = await api<T>(path, controller.signal);
        if (!controller.signal.aborted)
          setState({ path, data, updated: new Date() });
      } catch (e) {
        if (controller.signal.aborted) return;
        if (e instanceof ApiError && e.status === 401) {
          router.replace("/login");
          return;
        }
        setState({
          path,
          error: e instanceof Error ? e.message : "Monitoring unavailable",
        });
      } finally {
        if (!controller.signal.aborted)
          timer = setTimeout(load, live.status === "live" ? 60000 : interval);
      }
    }
    void load();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [path, interval, retry, router, live.revision, live.status]);
  return {
    ...(state.path === path ? state : { path }),
    refresh: () => setRetry((v) => v + 1),
  };
}
