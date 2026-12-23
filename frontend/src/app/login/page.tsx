"use client";
import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { Activity, ShieldCheck } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Button } from "@/components/ui/button";
import { api, type User } from "@/lib/noc";

export default function Login() {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const { setUser } = useAuth();
  const router = useRouter();
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const data = new FormData(event.currentTarget);
    try {
      setUser(
        await api<User>("auth/login", undefined, {
          username: data.get("username"),
          password: data.get("password"),
        }),
      );
      const next =
        new URLSearchParams(window.location.search).get("next") || "/";
      router.replace(
        /^\/(devices(\/\d+)?|alarms|sites|performance|system)?$/.test(next)
          ? next
          : "/",
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Sign-in failed");
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="flex min-h-screen items-center justify-center p-6">
      <div className="w-full max-w-md">
        <div className="mb-8 flex items-center gap-3">
          <Activity className="size-9 text-primary" />
          <div>
            <p className="text-xl font-bold">NOC Console</p>
            <p className="text-xs tracking-widest text-muted-foreground">
              NETWORK OPERATIONS CENTER
            </p>
          </div>
        </div>
        <section className="rounded-xl border bg-card p-7 shadow-xl">
          <h1 className="text-2xl font-semibold">Welcome to your console</h1>
          <p className="mt-2 text-sm leading-6 text-muted-foreground">
            Sign in to monitor the synthetic network.
          </p>
          <form onSubmit={submit} className="mt-7 space-y-5">
            <label className="block text-sm">
              Username
              <input
                name="username"
                autoComplete="username"
                required
                maxLength={80}
                className="noc-input mt-2 w-full"
                placeholder="Your demo username"
              />
            </label>
            <label className="block text-sm">
              Password
              <input
                name="password"
                type="password"
                autoComplete="current-password"
                required
                maxLength={128}
                className="noc-input mt-2 w-full"
              />
            </label>
            {error && (
              <p role="alert" className="text-sm text-red-300">
                {error}
              </p>
            )}
            <Button className="w-full" disabled={busy}>
              {busy ? "Signing in…" : "Sign in"}
            </Button>
          </form>
          <p className="mt-5 text-xs leading-5 text-muted-foreground">
            Demo accounts are documented in the project README. Admin operators
            can manage alarms; NOC viewers have read-only access.
          </p>
        </section>
        <p className="mt-6 flex items-center justify-center gap-2 text-xs text-muted-foreground">
          <ShieldCheck className="size-4" />
          Isolated lab · Fictional infrastructure only
        </p>
      </div>
    </main>
  );
}
