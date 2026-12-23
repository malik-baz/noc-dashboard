"use client";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { type MetricKey, type Performance, number, time } from "@/lib/noc";
import { Empty, Panel } from "./common";
export const chartMetrics: {
  key: MetricKey;
  title: string;
  unit: string;
  color: string;
}[] = [
  { key: "cpu_percent", title: "CPU utilization", unit: "%", color: "#73adff" },
  {
    key: "memory_percent",
    title: "Memory utilization",
    unit: "%",
    color: "#ac9aff",
  },
  { key: "latency_ms", title: "Latency", unit: " ms", color: "#50d1c5" },
  {
    key: "packet_loss_percent",
    title: "Packet loss",
    unit: "%",
    color: "#f6b76d",
  },
  {
    key: "bandwidth_mbps",
    title: "Device bandwidth · mean",
    unit: " Mbps",
    color: "#73adff",
  },
  {
    key: "interface_bandwidth_mbps",
    title: "Interface bandwidth · mean per port",
    unit: " Mbps",
    color: "#50d1c5",
  },
  {
    key: "interface_errors_per_second",
    title: "Interface errors · mean per port",
    unit: " /s",
    color: "#f28d9f",
  },
  {
    key: "availability_percent",
    title: "Device availability · observed",
    unit: "%",
    color: "#6ee7b7",
  },
];
export function MetricChart({
  data,
  metric,
  compact = false,
}: {
  data: Performance;
  metric: (typeof chartMetrics)[number];
  compact?: boolean;
}) {
  const hasValues = data.items.some((p) => p[metric.key] != null);
  const last = data.items.findLast((p) => p[metric.key] != null)?.[metric.key];
  return (
    <Panel title={metric.title}>
      <div className="px-5 pt-4">
        <span
          className="text-xl font-semibold tabular-nums"
          style={{ color: metric.color }}
        >
          {number(last, metric.unit, 2)}
        </span>
        <span className="ml-2 text-[10px] text-muted-foreground">
          latest bucket
        </span>
      </div>
      {hasValues ? (
        <div
          className="px-2 pb-3 pt-4"
          style={{ height: compact ? 170 : 220 }}
          role="img"
          aria-label={`${metric.title} historical chart. Latest observed bucket ${number(last, metric.unit)}.`}
        >
          <ResponsiveContainer width="100%" height="100%" minWidth={0}>
            <LineChart
              data={data.items}
              margin={{ top: 5, right: 18, left: -15, bottom: 0 }}
              accessibilityLayer
            >
              <CartesianGrid
                stroke="#253140"
                strokeDasharray="3 5"
                vertical={false}
              />
              <XAxis
                dataKey="recorded_at"
                tickFormatter={(s) =>
                  new Date(s).toLocaleTimeString([], {
                    hour: "2-digit",
                    minute: "2-digit",
                    ...(data.resolution_seconds >= 3600
                      ? { month: "short", day: "numeric" }
                      : {}),
                  })
                }
                minTickGap={55}
                tick={{ fill: "#95a4b7", fontSize: 10 }}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                domain={metric.unit === "%" ? [0, 100] : [0, "auto"]}
                tick={{ fill: "#95a4b7", fontSize: 10 }}
                tickLine={false}
                axisLine={false}
                width={60}
              />
              <Tooltip
                contentStyle={{
                  background: "#172230",
                  border: "1px solid #344458",
                  borderRadius: 8,
                  fontSize: 12,
                }}
                labelFormatter={(s) => time(String(s))}
                formatter={(v) => [
                  number(typeof v === "number" ? v : null, metric.unit, 3),
                  metric.title,
                ]}
              />
              <Line
                dataKey={metric.key}
                name={metric.title}
                stroke={metric.color}
                strokeWidth={2}
                dot={false}
                activeDot={{ r: 3 }}
                connectNulls={false}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <div className="min-h-40">
          <Empty>
            {metric.key === "interface_errors_per_second" &&
            data.resolution_seconds >= 3600
              ? "Choose 15m, 1h, or 6h for raw interface error rates."
              : "No observations for this period and scope."}
          </Empty>
        </div>
      )}
    </Panel>
  );
}
