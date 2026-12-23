# Long strings are the synthetic document body, not executable source structure.
# ruff: noqa: E501
RUNBOOKS = [
    {
        "slug": "wan-outage",
        "title": "Synthetic WAN Outage Troubleshooting",
        "category": "wan",
        "sections": [
            (
                "Purpose and triage",
                "DEMO DOCUMENTATION — fictional infrastructure only. Confirm the affected site and edge router, check whether the secondary WAN path is available, correlate device-unreachable, latency, and packet-loss alarms, and establish the incident start time. Treat a failed primary router with degraded downstream devices as partial site connectivity over the backup path.",
            ),
            (
                "Investigation",
                "Check edge-router reachability and its WAN interfaces. Compare packet loss and latency on both edge routers. Confirm the core-facing uplinks and firewall reachability. Review recent change events and upstream provider status in a real environment; this demo has no provider connection. Avoid restarting equipment until reachability, power, and path redundancy are understood.",
            ),
            (
                "Recovery and escalation",
                "Fail traffic to the verified backup path when permitted, preserve logs, and validate DNS and application reachability from the site. Escalate when both WAN paths fail, the backup path is saturated, or service remains degraded after the primary path returns. Recovery requires stable probes, cleared alarms, healthy topology, and an incident timeline.",
            ),
        ],
    },
    {
        "slug": "high-cpu",
        "title": "Synthetic High CPU Troubleshooting",
        "category": "resource",
        "sections": [
            (
                "Triage",
                "DEMO DOCUMENTATION. Confirm CPU duration and trend, current health, active alarms, and whether latency or packet loss rose at the same time. Identify whether the device is a core, edge, security, or access device before assessing impact.",
            ),
            (
                "Investigation",
                "Inspect the busiest control-plane processes, routing churn, broadcast storms, logging volume, and management polling. Compare with the pre-event baseline and connected-device events. Do not reload a core device solely because CPU crossed a threshold.",
            ),
            (
                "Recovery",
                "Remove or rate-limit the verified workload, validate routing adjacencies and forwarding, and observe CPU below the clear threshold for a stable interval. Escalate sustained core CPU above 90 percent or any accompanying packet loss.",
            ),
        ],
    },
    {
        "slug": "packet-loss",
        "title": "Synthetic Packet Loss Troubleshooting",
        "category": "performance",
        "sections": [
            (
                "Triage",
                "DEMO DOCUMENTATION. Define the affected site and path, confirm loss from more than one probe, compare latency, and identify interface error increases. Determine whether loss is isolated to one edge device or shared by downstream devices.",
            ),
            (
                "Investigation",
                "Check interface counters, duplex and speed, utilization, queue drops, optical levels, routing changes, and alternate-path behavior. Correlate the first loss alarm with recent events. Test hop by hop in a real environment using approved tools.",
            ),
            (
                "Recovery",
                "Correct the verified physical, congestion, or routing cause. Confirm packet loss below one percent, normal latency, stable counters, and cleared downstream alarms before closing the incident.",
            ),
        ],
    },
    {
        "slug": "device-unreachable",
        "title": "Synthetic Interface and Device Unreachable Troubleshooting",
        "category": "availability",
        "sections": [
            (
                "Triage",
                "DEMO DOCUMENTATION. Verify the management probe, device power, upstream reachability, and whether one interface or the entire device is unavailable. Check connected devices and topology to estimate blast radius.",
            ),
            (
                "Investigation",
                "For an admin-up interface that is down, inspect cable or optics, remote-end state, errors, negotiation, and recent changes. For a whole device, verify power and redundant management paths before console access or reload.",
            ),
            (
                "Recovery",
                "Restore the verified link or device, then confirm interfaces are operational, probes are stable, forwarding is healthy, and dependent alarms recover. Escalate a core or edge outage immediately under the incident procedure.",
            ),
        ],
    },
    {
        "slug": "core-switch-failure",
        "title": "Synthetic Core Switch Failure Troubleshooting",
        "category": "core",
        "sections": [
            (
                "Immediate actions",
                "DEMO DOCUMENTATION. Declare a major incident, confirm which core switch failed, verify its peer and redundant uplinks, and map degraded distribution, access, and wireless dependencies from topology. Protect the surviving core from overload.",
            ),
            (
                "Investigation",
                "Check power, supervisors, stack or virtual-chassis state, fabric health, routing adjacencies, spanning tree, port channels, and environmental alarms. Compare the failure time with changes and upstream events. Do not reload the surviving core during reduced redundancy.",
            ),
            (
                "Recovery",
                "Restore the failed member or approved redundancy, verify control-plane convergence, forwarding, port channels, and dependent device health. Keep the incident open until the surviving path load normalizes and alarms clear.",
            ),
        ],
    },
    {
        "slug": "incident-escalation",
        "title": "Synthetic NOC Incident Escalation Procedure",
        "category": "operations",
        "sections": [
            (
                "Severity and ownership",
                "DEMO DOCUMENTATION. Assign one incident owner. Critical includes site isolation, core failure, or multiple essential paths unavailable. Major includes material degradation with redundancy remaining. Record start, detection, affected sites and devices, and current workaround.",
            ),
            (
                "Escalation",
                "Escalate critical incidents immediately to the fictional network lead and incident manager. Provide observed facts, current alarms, topology scope, actions attempted, and the next decision time. Never include real credentials in incident notes.",
            ),
            (
                "Closure",
                "Confirm stable service, recovered alarms, monitoring coverage, and user-impact validation. Record probable cause separately from confirmed cause, preserve the timeline, and schedule a review for critical or recurring incidents.",
            ),
        ],
    },
]
