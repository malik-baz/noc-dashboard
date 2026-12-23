"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";
import {
  Activity,
  BarChart3,
  Bell,
  BookOpen,
  CircleHelp,
  Cpu,
  FlaskConical,
  Gauge,
  LayoutDashboard,
  MapPin,
  Menu,
  Network,
  Radio,
  Settings2,
  ShieldCheck,
  Sparkles,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useAuth } from "@/components/auth-provider";
import { useLive } from "@/components/noc/live-provider";
import { api } from "@/lib/noc";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";

const navigation = [
  { label: "Overview", icon: LayoutDashboard, href: "/", phase: 1 },
  { label: "Devices", icon: Cpu, href: "/devices", phase: 3 },
  { label: "Alarms", icon: Bell, href: "/alarms", phase: 3 },
  { label: "Topology", icon: Network, href: "/topology", phase: 5 },
  { label: "Performance", icon: Gauge, href: "/performance", phase: 3 },
  { label: "Sites", icon: MapPin, href: "/sites", phase: 3 },
  { label: "Management Report", icon: BarChart3, href: "/reports", phase: 11 },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const { user, setUser } = useAuth();
  const live = useLive();
  const router = useRouter();
  const [logoutError, setLogoutError] = useState("");
  const deviceContext = pathname.match(/^\/devices\/(\d+)$/)?.[1];
  const assistantHref = `/assistant?from=${encodeURIComponent(pathname)}${deviceContext ? `&device_id=${deviceContext}` : ""}`;
  if (pathname === "/login") return children;

  return (
    <TooltipProvider delayDuration={200}>
      <a
        href="#main-content"
        className="sr-only z-50 rounded-md bg-primary p-3 text-primary-foreground focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
      >
        Skip to content
      </a>
      <div className="min-h-screen md:grid md:grid-cols-[224px_minmax(0,1fr)]">
        <div className="flex items-center justify-between border-b border-border bg-card px-4 py-3 md:hidden">
          <Link href="/" className="flex items-center gap-2 font-semibold">
            <Activity className="size-5 text-primary" />
            NOC Console
          </Link>
          <Button
            variant="ghost"
            size="icon"
            aria-label={mobileOpen ? "Close navigation" : "Open navigation"}
            aria-expanded={mobileOpen}
            aria-controls="sidebar"
            onClick={() => setMobileOpen(!mobileOpen)}
          >
            {mobileOpen ? <X /> : <Menu />}
          </Button>
        </div>
        <aside
          id="sidebar"
          className={cn(
            "flex-col border-r border-border bg-[#0e1620] md:sticky md:top-0 md:flex md:h-screen md:overflow-y-auto",
            mobileOpen ? "flex" : "hidden",
          )}
        >
          <Link
            href="/"
            onClick={() => setMobileOpen(false)}
            className="hidden h-[76px] shrink-0 items-center gap-3 border-b border-border px-5 md:flex"
          >
            <span className="flex size-9 items-center justify-center rounded-lg border border-primary/25 bg-primary/10">
              <Activity className="size-5 text-primary" />
            </span>
            <span>
              <span className="block text-base font-bold tracking-tight">
                NOC Console
              </span>
              <span className="block text-xs tracking-wider text-muted-foreground">
                NETWORK OPS
              </span>
            </span>
          </Link>
          <div className="px-4 pb-4 pt-5">
            <div className="flex items-center gap-3 rounded-md border border-border bg-card p-3">
              <span className="rounded bg-accent p-1.5">
                <FlaskConical className="size-4 text-primary" />
              </span>
              <div className="min-w-0 flex-1">
                <p className="text-sm font-medium">Synthetic lab</p>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  Local workspace
                </p>
              </div>
              <Tooltip>
                <TooltipTrigger asChild>
                  <CircleHelp
                    tabIndex={0}
                    aria-label="Workspace information"
                    className="size-3.5 text-muted-foreground"
                  />
                </TooltipTrigger>
                <TooltipContent>
                  This demo has no connection to real network infrastructure.
                </TooltipContent>
              </Tooltip>
            </div>
          </div>
          <nav aria-label="Main navigation" className="space-y-1 px-3">
            <p className="px-3 pb-2 text-xs font-medium tracking-widest text-muted-foreground">
              MONITOR
            </p>
            {navigation.map((item) =>
              item.href ? (
                <Link
                  key={item.label}
                  href={item.href}
                  onClick={() => setMobileOpen(false)}
                  aria-current={
                    pathname === item.href ||
                    (item.href !== "/" && pathname.startsWith(item.href + "/"))
                      ? "page"
                      : undefined
                  }
                  className={cn(
                    "flex items-center gap-3 rounded-md px-3 py-2.5 text-sm",
                    pathname === item.href ||
                      (item.href !== "/" &&
                        pathname.startsWith(item.href + "/"))
                      ? "border border-primary/20 bg-primary/10 font-medium text-primary"
                      : "text-muted-foreground hover:bg-accent",
                  )}
                >
                  <item.icon className="size-[18px]" />
                  {item.label}
                </Link>
              ) : (
                <Tooltip key={item.label}>
                  <TooltipTrigger asChild>
                    <span
                      tabIndex={0}
                      role="link"
                      aria-disabled="true"
                      className="flex cursor-default items-center gap-3 rounded-md px-3 py-2.5 text-sm text-muted-foreground"
                    >
                      <item.icon className="size-[18px] opacity-65" />
                      {item.label}
                      <span className="ml-auto text-xs text-muted-foreground/80">
                        Soon
                      </span>
                    </span>
                  </TooltipTrigger>
                  <TooltipContent>
                    {item.label} will be connected in Phase {item.phase}.
                  </TooltipContent>
                </Tooltip>
              ),
            )}
            <div className="my-5 border-t border-border" />
            <p className="px-3 pb-2 text-xs font-medium tracking-widest text-muted-foreground">
              WORKSPACE
            </p>
            <Link
              href={assistantHref}
              onClick={() => setMobileOpen(false)}
              aria-current={pathname === "/assistant" ? "page" : undefined}
              className={cn(
                "flex items-center gap-3 rounded-md px-3 py-2.5 text-sm",
                pathname === "/assistant"
                  ? "border border-primary/20 bg-primary/10 font-medium text-primary"
                  : "text-muted-foreground hover:bg-accent",
              )}
            >
              <Sparkles className="size-[18px]" />
              AI Assistant
            </Link>
            {user?.role === "admin" && (
              <Link
                href="/demo"
                onClick={() => setMobileOpen(false)}
                aria-current={pathname === "/demo" ? "page" : undefined}
                className={cn(
                  "flex items-center gap-3 rounded-md px-3 py-2.5 text-sm",
                  pathname === "/demo"
                    ? "border border-primary/20 bg-primary/10 font-medium text-primary"
                    : "text-muted-foreground hover:bg-accent",
                )}
              >
                <FlaskConical className="size-[18px]" />
                Demo controls
              </Link>
            )}
            <Link
              href="/system"
              onClick={() => setMobileOpen(false)}
              aria-current={pathname === "/system" ? "page" : undefined}
              className={cn(
                "flex items-center gap-3 rounded-md px-3 py-2.5 text-sm",
                pathname === "/system"
                  ? "border border-primary/20 bg-primary/10 font-medium text-primary"
                  : "text-muted-foreground hover:bg-accent",
              )}
            >
              <Settings2 className="size-[18px]" />
              System status
            </Link>
          </nav>
          <div className="mt-auto p-4">
            <div className="rounded-lg border border-border bg-card p-3.5">
              <div className="mb-2 flex items-center gap-2 text-sm font-medium">
                <ShieldCheck className="size-4 text-primary" />
                Isolated demo
              </div>
              <p className="text-xs leading-5 text-muted-foreground">
                Synthetic telemetry only.
                <br />
                No production connections.
              </p>
            </div>
            <div className="mt-4 flex items-center gap-2 px-1 text-xs text-muted-foreground">
              <span className="font-mono">v0.7.0</span>
              <span>·</span>
              <span>Monitoring console</span>
            </div>
          </div>
        </aside>
        <div className="min-w-0">
          <header className="flex min-h-[76px] flex-wrap items-center justify-between gap-3 border-b border-border bg-background px-5 py-4 lg:px-8">
            <div className="flex items-center gap-2 text-sm">
              <span className="text-muted-foreground">Workspace</span>
              <span className="px-1 text-muted-foreground/60">/</span>
              <span>
                {pathname === "/system"
                  ? "System status"
                  : pathname === "/demo"
                    ? "Demo controls"
                    : pathname === "/assistant"
                      ? "AI Assistant"
                      : navigation.find(
                          (i) =>
                            i.href &&
                            (pathname === i.href ||
                              (i.href !== "/" &&
                                pathname.startsWith(i.href + "/"))),
                        )?.label || "Console"}
              </span>
            </div>
            <div className="flex items-center gap-4">
              <Badge
                className={
                  live.status === "live"
                    ? "border-primary/20 bg-primary/5 text-primary"
                    : "border-amber-400/25 bg-amber-400/5 text-amber-200"
                }
              >
                <Radio className="size-3" />
                {live.status === "live" ? "LIVE" : "RECONNECTING"}
              </Badge>
              <Badge className="border-primary/20 bg-primary/5 text-primary">
                <FlaskConical className="size-3" />
                DEMO ENVIRONMENT
              </Badge>
              <span className="hidden h-6 w-px bg-border sm:block" />
              <Tooltip>
                <TooltipTrigger asChild>
                  <div
                    tabIndex={0}
                    className="hidden items-center gap-2 sm:flex"
                  >
                    <span className="flex size-8 items-center justify-center rounded-full border border-border bg-muted text-xs font-semibold">
                      {user?.role === "admin" ? "AO" : "NV"}
                    </span>
                    <span className="text-sm">
                      {user?.username}
                      <span className="block text-[10px] text-muted-foreground">
                        {user?.role === "admin"
                          ? "Admin / Demo Operator"
                          : "Read-only NOC User"}
                      </span>
                    </span>
                  </div>
                </TooltipTrigger>
                <TooltipContent>
                  {user?.role === "admin"
                    ? "Can acknowledge and close demo alarms."
                    : "Can view monitoring data. Alarm changes require an admin."}
                </TooltipContent>
              </Tooltip>
              <Button
                variant="ghost"
                size="sm"
                onClick={async () => {
                  try {
                    await api("auth/logout", undefined, {});
                    setUser(null);
                    router.replace("/login");
                  } catch {
                    setLogoutError("Sign-out failed. Retry.");
                  }
                }}
              >
                Sign out
              </Button>
              {logoutError && (
                <span role="alert" className="text-xs text-red-300">
                  {logoutError}
                </span>
              )}
            </div>
          </header>
          <main id="main-content" className="mx-auto max-w-[1700px] p-5 lg:p-8">
            {children}
          </main>
          <footer className="mx-5 flex flex-wrap items-center justify-between gap-3 border-t border-border py-4 text-xs text-muted-foreground lg:mx-8">
            <span className="flex items-center gap-2">
              <Radio className="size-3.5" />
              Synthetic Network Lab
            </span>
            <span className="flex items-center gap-2">
              <BookOpen className="size-3.5" />
              Minimal AI + RAG demo · Live tools and runbooks
            </span>
          </footer>
        </div>
      </div>
    </TooltipProvider>
  );
}
