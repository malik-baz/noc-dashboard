"use client";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";
import { usePathname, useRouter } from "next/navigation";
import { api, ApiError, type User } from "@/lib/noc";
import { Button } from "@/components/ui/button";
import { LiveProvider } from "@/components/noc/live-provider";

const AuthContext = createContext<{
  user: User | null;
  setUser: (user: User | null) => void;
}>({ user: null, setUser: () => {} });
export const useAuth = () => useContext(AuthContext);
export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const pathname = usePathname();
  const router = useRouter();
  const onExpired = useCallback(() => {
    setUser(null);
    router.replace("/login");
  }, [router]);
  useEffect(() => {
    if (pathname === "/login") return;
    const controller = new AbortController();
    api<User>("auth/me", controller.signal)
      .then((u) => {
        setUser(u);
        setError("");
      })
      .catch((e) => {
        if (controller.signal.aborted) return;
        setUser(null);
        if (e instanceof ApiError && e.status === 401)
          router.replace(`/login?next=${encodeURIComponent(pathname)}`);
        else
          setError(
            "Sign-in service unavailable. Check the local services and retry.",
          );
      });
    return () => controller.abort();
  }, [pathname, router, attempt]);
  return (
    <AuthContext.Provider value={{ user, setUser }}>
      {pathname === "/login" || user ? (
        <LiveProvider
          active={Boolean(user) && pathname !== "/login"}
          onExpired={onExpired}
        >
          {children}
        </LiveProvider>
      ) : (
        <main
          className="mx-auto mt-32 max-w-md rounded-xl border bg-card p-8"
          aria-live="polite"
        >
          <h1 className="text-xl font-semibold">NOC Console</h1>
          <p className="my-4 text-muted-foreground">
            {error || "Checking your session…"}
          </p>
          {error && (
            <Button onClick={() => setAttempt(attempt + 1)}>
              Retry connection
            </Button>
          )}
        </main>
      )}
    </AuthContext.Provider>
  );
}
