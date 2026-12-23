"use client";
import { useMemo, useState } from "react";
import { Network, Search } from "lucide-react";
import {
  time,
  type Topology as TopologyData,
  type TopologyNode,
} from "@/lib/noc";
import { usePoll } from "./use-poll";
import { Empty, Notice, PageTitle, Select, Status } from "./common";

const statusColor: Record<string, string> = {
  up: "#22c55e",
  degraded: "#eab308",
  down: "#ef4444",
  unknown: "#64748b",
};
const linkColor: Record<string, string> = {
  wan: "#38bdf8",
  peer: "#a78bfa",
  uplink: "#64748b",
  security: "#f59e0b",
  access: "#475569",
  wireless: "#334155",
};
const groupWidth = 560;
const groupHeight = 390;

function localPosition(node: TopologyNode, peers: TopologyNode[]) {
  const same = peers.filter(
    (candidate) => candidate.device_type === node.device_type,
  );
  const index = same.findIndex((candidate) => candidate.id === node.id);
  if (node.device_type === "router") return { x: 95 + index * 120, y: 78 };
  if (node.device_type === "firewall") return { x: 395, y: 78 };
  if (node.device_type === "switch") return { x: 68 + index * 102, y: 194 };
  return { x: 40 + index * 63, y: 310 };
}

export function Topology() {
  const [site, setSite] = useState("");
  const [kind, setKind] = useState("");
  const [search, setSearch] = useState("");
  const data = usePoll<TopologyData>(
    `topology${site ? `?site_id=${site}` : ""}`,
  );
  const model = useMemo(() => {
    if (!data.data) return null;
    const needle = search.trim().toLowerCase();
    const nodes = data.data.nodes.filter(
      (node) =>
        (!kind || node.device_type === kind) &&
        (!needle || node.hostname.toLowerCase().includes(needle)),
    );
    const visible = new Set(nodes.map((node) => node.id));
    const positions = new Map<number, { x: number; y: number }>();
    data.data.sites.forEach((currentSite, siteIndex) => {
      const peers = data.data!.nodes.filter(
        (node) => node.site_id === currentSite.id,
      );
      const origin = site
        ? { x: 0, y: 0 }
        : {
            x: (siteIndex % 2) * groupWidth,
            y: Math.floor(siteIndex / 2) * groupHeight,
          };
      for (const node of peers) {
        const local = localPosition(node, peers);
        positions.set(node.id, {
          x: origin.x + local.x,
          y: origin.y + local.y,
        });
      }
    });
    return {
      nodes,
      links: data.data.links.filter(
        (link) =>
          visible.has(link.source_device_id) &&
          visible.has(link.target_device_id),
      ),
      positions,
    };
  }, [data.data, kind, search, site]);
  const width = site ? groupWidth : groupWidth * 2;
  const height = site ? groupHeight : groupHeight * 2;
  return (
    <div className="space-y-5">
      <PageTitle
        title="Network topology"
        description="Live health across the fictional WAN, security, switching, and wireless layers."
        updated={data.updated}
        refresh={data.refresh}
      />
      <Notice
        loading={!data.data && !data.error}
        error={data.error}
        retry={data.refresh}
      />
      {data.data && (
        <>
          <div className="flex flex-wrap items-end gap-3 rounded-lg border bg-card p-4">
            <Select
              label="Site"
              value={site}
              onChange={setSite}
              options={[
                ["", "All sites"],
                ...data.data.sites.map(
                  (item) => [String(item.id), item.name] as [string, string],
                ),
              ]}
            />
            <Select
              label="Device type"
              value={kind}
              onChange={setKind}
              options={[
                ["", "All device types"],
                ["router", "Routers"],
                ["switch", "Switches"],
                ["firewall", "Firewalls"],
                ["access_point", "Access points"],
              ]}
            />
            <label className="flex min-w-56 flex-1 flex-col gap-1.5 text-xs text-muted-foreground">
              Search devices
              <span className="relative">
                <Search className="absolute left-3 top-2.5 size-4" />
                <input
                  className="noc-input w-full pl-9"
                  value={search}
                  maxLength={80}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Hostname"
                />
              </span>
            </label>
            <div className="text-right text-xs text-muted-foreground">
              <p>
                {model?.nodes.length ?? 0} nodes · {model?.links.length ?? 0}{" "}
                visible links
              </p>
              <p>Observed {time(data.data.observed_at)}</p>
            </div>
          </div>
          <div className="flex flex-wrap gap-x-5 gap-y-2 rounded-lg border bg-card px-4 py-3 text-xs">
            {Object.entries(statusColor).map(([name, color]) => (
              <span className="flex items-center gap-2 capitalize" key={name}>
                <span
                  className="size-2.5 rounded-full"
                  style={{ background: color }}
                />
                {name}
              </span>
            ))}
            <span className="ml-auto text-muted-foreground">
              Select a node for details. Dashed links are WAN paths; red/amber
              links indicate affected endpoints.
            </span>
          </div>
          {model?.nodes.length ? (
            <div className="overflow-auto rounded-lg border bg-[#09111b] p-2 shadow-inner">
              <svg
                viewBox={`0 0 ${width} ${height}`}
                className="min-h-[600px] min-w-[850px] w-full"
                role="group"
                aria-label={`Network topology with ${model.nodes.length} devices and ${model.links.length} connections`}
              >
                {data.data.sites.map((currentSite, index) => {
                  const x = site ? 5 : (index % 2) * groupWidth + 5;
                  const y = site ? 5 : Math.floor(index / 2) * groupHeight + 5;
                  return (
                    <g key={currentSite.id}>
                      <rect
                        x={x}
                        y={y}
                        width={550}
                        height={380}
                        rx={14}
                        fill="#0e1824"
                        stroke="#253244"
                      />
                      <text
                        x={x + 18}
                        y={y + 27}
                        fill="#e2e8f0"
                        fontSize="14"
                        fontWeight="700"
                      >
                        {currentSite.name}
                      </text>
                      <text x={x + 18} y={y + 46} fill="#8fa1b6" fontSize="10">
                        {currentSite.devices} devices ·{" "}
                        {currentSite.active_alarms} active alarms ·{" "}
                        {Math.round(currentSite.health_score ?? 0)}% health
                      </text>
                    </g>
                  );
                })}
                {model.links.map((link) => {
                  const source = model.positions.get(link.source_device_id)!;
                  const target = model.positions.get(link.target_device_id)!;
                  const endpointStates = model.nodes
                    .filter(
                      (node) =>
                        node.id === link.source_device_id ||
                        node.id === link.target_device_id,
                    )
                    .map((node) => node.status);
                  const affected = endpointStates.includes("down")
                    ? "down"
                    : endpointStates.includes("degraded")
                      ? "degraded"
                      : null;
                  return (
                    <line
                      key={link.id}
                      x1={source.x}
                      y1={source.y}
                      x2={target.x}
                      y2={target.y}
                      stroke={
                        affected
                          ? statusColor[affected]
                          : linkColor[link.link_type]
                      }
                      strokeWidth={link.link_type === "wan" ? 2.5 : 1.2}
                      strokeDasharray={
                        link.link_type === "wan" ? "7 5" : undefined
                      }
                      opacity={link.link_type === "wireless" ? 0.5 : 0.78}
                    >
                      <title>
                        {link.description}
                        {affected ? ` · ${affected} endpoint` : ""}
                      </title>
                    </line>
                  );
                })}
                {model.nodes.map((node) => {
                  const point = model.positions.get(node.id)!;
                  const color = statusColor[node.status] ?? statusColor.unknown;
                  return (
                    <a
                      key={node.id}
                      href={`/devices/${node.id}`}
                      aria-label={`${node.hostname}, ${node.device_type}, ${node.status}, health ${Math.round(node.health_score)} percent`}
                    >
                      <g className="cursor-pointer outline-none hover:brightness-125 focus:brightness-125">
                        <rect
                          x={point.x - 43}
                          y={point.y - 16}
                          width="86"
                          height="32"
                          rx="7"
                          fill="#111c29"
                          stroke={color}
                          strokeWidth="2"
                        />
                        <circle
                          cx={point.x - 32}
                          cy={point.y}
                          r="4"
                          fill={color}
                        />
                        <text
                          x={point.x - 24}
                          y={point.y + 3}
                          fill="#dce6f2"
                          fontSize="8.5"
                          fontFamily="ui-monospace, monospace"
                        >
                          {node.hostname}
                        </text>
                        <title>
                          {node.hostname} · {node.device_type.replace("_", " ")}{" "}
                          · {node.status} · {Math.round(node.health_score)}%
                          health
                        </title>
                      </g>
                    </a>
                  );
                })}
              </svg>
            </div>
          ) : (
            <Empty>
              <Network className="mx-auto mb-2 size-6" />
              No devices match these topology filters.
            </Empty>
          )}
          <div className="flex flex-wrap gap-2 text-xs text-muted-foreground">
            {data.data.sites.map((item) => (
              <span key={item.id} className="rounded border px-2 py-1">
                <Status
                  value={
                    item.devices_down
                      ? "down"
                      : item.devices_degraded
                        ? "degraded"
                        : "up"
                  }
                />{" "}
                {item.name}
              </span>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
