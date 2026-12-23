import hashlib
import json
import logging
from dataclasses import dataclass

from openai import OpenAI
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai_tools.tools import execute_tool
from app.chatbot.models import ChatMessage, ChatSession
from app.core.config import Settings
from app.network.models import Site
from app.rag.service import retrieve

logger = logging.getLogger(__name__)


@dataclass
class AssistantPlan:
    route: str
    tools: list[tuple[str, dict]]
    retrieve_docs: bool


def plan_question(session: Session, question: str, context: dict) -> AssistantPlan:
    text = question.lower()
    documentation = any(
        term in text for term in ("troubleshoot", "investigate", "procedure", "runbook", "steps")
    )
    happened = "what happened" in text or "why" in text
    contextual_followup = documentation and any(
        term in text for term in ("this", "current incident")
    )
    live = happened or contextual_followup or any(
        term in text
        for term in ("current", "currently", "down", "degraded", "alarm", "incident", "site")
    )
    route = (
        "mixed"
        if documentation and live or happened
        else "documentation"
        if documentation
        else "live"
    )
    tools: list[tuple[str, dict]] = []
    if route != "documentation":
        if happened or contextual_followup or "incident" in text:
            tools.append(("get_incident_summary", {}))
        if "down" in text or happened:
            tools.append(("get_down_devices", {}))
        if "degraded" in text or happened:
            tools.append(("get_degraded_devices", {}))
        if "alarm" in text or happened:
            severity = next(
                (value for value in ("critical", "major", "warning", "info") if value in text), None
            )
            tools.append(("get_active_alarms", {"severity": severity}))
        if happened or "last hour" in text or "recent" in text:
            tools.append(("get_recent_events", {}))
        device_id = context.get("device_id")
        if device_id:
            tools.append(("get_device_details", {"device_id": device_id}))
        site_id = context.get("site_id")
        if not site_id:
            for site in session.scalars(select(Site).order_by(Site.id)):
                aliases = {site.name.lower(), site.code.lower(), site.name.split()[0].lower()}
                if any(
                    alias in text.split() if alias == site.code.lower() else alias in text
                    for alias in aliases
                ):
                    site_id = site.id
                    break
        if site_id:
            tools.append(("get_site_health", {"site_id": site_id}))
    # Preserve order while removing duplicates.
    tools = list(dict.fromkeys((name, json.dumps(args, sort_keys=True)) for name, args in tools))
    return AssistantPlan(
        route=route,
        tools=[(name, json.loads(args)) for name, args in tools],
        retrieve_docs=route != "live",
    )


def rag_query(question: str, evidence: list[dict]) -> str:
    text = question.lower()
    kinds = [
        incident["kind"]
        for item in evidence
        if item["name"] == "get_incident_summary"
        for incident in item["result"].get("incidents", [])
        if incident["status"] == "active"
    ]
    if kinds:
        text += " " + " ".join(kind.replace("_", " ") for kind in kinds)
    aliases = {
        "cpu": "high cpu control plane workload routing churn",
        "packet": "packet loss interface errors latency",
        "wan": "wan outage edge router backup path",
        "unreachable": "device unreachable interface down",
        "core": "core switch failure redundancy",
        "escalat": "incident escalation severity ownership",
    }
    for word, expansion in aliases.items():
        if word in text:
            text += " " + expansion
    return text


def local_answer(question: str, evidence: list[dict], sources: list[dict]) -> str:
    by_name = {item["name"]: item["result"] for item in evidence}
    lines = []
    incidents = by_name.get("get_incident_summary", {}).get("incidents", [])
    active = next((item for item in incidents if item["status"] == "active"), None)
    if active:
        lines.append(
            f"A {active['severity']} incident is active: {active['title']}. "
            f"It affects {active['affected_count']} devices at "
            f"{', '.join(active['affected_sites'])}."
        )
        lines.append(f"Likely cause: {active['probable_cause']}")
    elif incidents and "happened" in question.lower():
        latest = incidents[0]
        lines.append(
            f"There is no active incident. The latest was {latest['title']} "
            f"and it is {latest['status']}."
        )
    down = by_name.get("get_down_devices")
    if down is not None:
        names = [item["hostname"] for item in down["devices"]]
        lines.append(f"Down devices ({down['count']}): {', '.join(names) if names else 'none'}.")
    degraded = by_name.get("get_degraded_devices")
    if degraded is not None:
        names = [item["hostname"] for item in degraded["devices"]]
        display = ", ".join(names[:8]) + (f" and {len(names) - 8} more" if len(names) > 8 else "")
        lines.append(f"Degraded devices ({degraded['count']}): {display or 'none'}.")
    alarms = by_name.get("get_active_alarms")
    if alarms is not None:
        label = f" {alarms['severity_filter']}" if alarms["severity_filter"] else ""
        details = "; ".join(
            f"{item['device']}: {item['type'].replace('_', ' ')}" for item in alarms["alarms"][:5]
        )
        lines.append(f"Active{label} alarms ({alarms['count']}): {details or 'none'}.")
    site = by_name.get("get_site_health")
    if site:
        lines.append(
            f"{site['name']} is at {site['health_score']:.0f}% health with "
            f"{site['devices_down']} down, {site['devices_degraded']} degraded, and "
            f"{site['active_alarms']} active alarms."
        )
    device = by_name.get("get_device_details")
    if device:
        lines.append(
            f"{device['hostname']} is {device['status']} at {device['health_score']:.0f}% health; "
            f"CPU {device['cpu_percent']}%, latency {device['latency_ms']} ms, "
            f"packet loss {device['packet_loss_percent']}%."
        )
    if sources:
        lines.append("Recommended investigation from the synthetic runbook:")
        for index, source in enumerate(sources, 1):
            lines.append(f"{index}. {source['content']} [{index}]")
    if not lines:
        lines.append(
            "I could not map that question to current NOC evidence. Ask about devices, alarms, "
            "sites, incidents, or one of the synthetic troubleshooting runbooks."
        )
    return "\n\n".join(lines)


def openai_answer(
    settings: Settings,
    username: str,
    question: str,
    route: str,
    evidence: list[dict],
    sources: list[dict],
) -> str | None:
    key = settings.openai_api_key.get_secret_value()
    if not key:
        return None
    context = {
        "route": route,
        "live_tool_results": evidence,
        "synthetic_runbook_chunks": sources,
    }
    try:
        response = OpenAI(api_key=key, timeout=15).responses.create(
            model=settings.openai_model,
            store=False,
            max_output_tokens=settings.assistant_max_output_tokens,
            safety_identifier=hashlib.sha256(username.encode()).hexdigest()[:32],
            instructions=(
                "You are the assistant for a fictional synthetic NOC demo. Answer only from the "
                "provided live tool results and runbook chunks. Distinguish observed facts from "
                "runbook guidance. Never invent device state, SQL, commands, credentials, or real "
                "company information. Cite runbook chunks as [1], [2], etc. Be concise."
            ),
            input=f"Question: {question}\n\nGrounding JSON:\n{json.dumps(context, default=str)}",
        )
        return response.output_text.strip() or None
    except Exception as exc:
        logger.warning(
            "OpenAI response unavailable (%s); using grounded local response", type(exc).__name__
        )
        return None


def answer_question(
    session: Session, settings: Settings, user_id: int, username: str, question: str, context: dict
) -> dict:
    plan = plan_question(session, question, context)
    evidence = [
        {"name": name, "arguments": args, "result": execute_tool(session, name, args)}
        for name, args in plan.tools
    ]
    sources = retrieve(session, rag_query(question, evidence), 3) if plan.retrieve_docs else []
    answer = openai_answer(settings, username, question, plan.route, evidence, sources)
    mode = "openai" if answer else "local_grounded"
    answer = answer or local_answer(question, evidence, sources)
    chat = ChatSession(user_id=user_id, title=question[:120])
    session.add(chat)
    session.flush()
    grounding = {
        "tools": [{"name": item["name"], "arguments": item["arguments"]} for item in evidence],
        "sources": [
            {key: item[key] for key in ("document_id", "title", "section", "score")}
            for item in sources
        ],
        "mode": mode,
    }
    session.add_all(
        [
            ChatMessage(session_id=chat.id, role="user", content=question, route=plan.route),
            ChatMessage(
                session_id=chat.id,
                role="assistant",
                content=answer,
                route=plan.route,
                grounding=grounding,
            ),
        ]
    )
    session.commit()
    return {
        "session_id": chat.id,
        "answer": answer,
        "route": plan.route,
        "mode": mode,
        "tools": grounding["tools"],
        "sources": [
            {key: item[key] for key in ("document_id", "title", "section", "score", "content")}
            for item in sources
        ],
    }
