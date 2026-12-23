# Minimal AI + RAG demo verification

This release combines the originally planned AI tools, RAG and assistant work into one
tightly scoped demonstration. It reuses the Phase 1–6 network, simulator, incidents,
authentication and real-time services.

## Demonstration

1. Start the stack with `docker compose up --build -d --wait --wait-timeout 180`.
2. Open <http://localhost:3000>, sign in as `demo-admin`, and open **Demo controls**.
3. Select **Normal Operations**, then **Trigger WAN Outage**.
4. Confirm Riyadh changes in Overview, Alarms and Topology.
5. Open **AI Assistant** and ask **What happened?**
6. Confirm the answer lists actual affected network state, identifies the live incident,
   displays the controlled tools used, cites **Synthetic WAN Outage Troubleshooting**, and
   recommends investigation steps from that runbook.
7. Ask **What devices are currently down?**, **What are the current critical alarms?**,
   **How do I troubleshoot high CPU?**, and **What happened to the Jeddah site and what
   should I investigate?**. The UI labels each live, documentation or mixed route.
8. Return to **Demo controls** and select **Normal Operations**. Confirm recovery events,
   resolved alarms and healthy topology state.

`OPENAI_API_KEY` is optional. With no key, `mode: local_grounded` produces the demo answer
from the same controlled tool results and retrieved pgvector chunks. With a valid key,
`mode: openai` uses the configured Responses API model. No key is exposed to the frontend.

## Verification commands

```sh
docker compose run --rm --no-deps backend-tests pytest -q \
  tests/test_assistant_rag.py tests/test_health_api.py
docker compose run --rm --no-deps backend-tests ruff check \
  app tests/test_assistant_rag.py tests/test_health_api.py
cd frontend
npm run typecheck
npm run lint
npm test -- --run src/components/noc/assistant.test.tsx \
  src/app/api/noc/[...path]/route.test.ts
```

The backend integration test triggers the real WAN scenario endpoint and verifies current
incident/device/alarm/event evidence, WAN runbook retrieval and persisted grounding. It also
checks the four required questions, rejects unknown tools and SQL-like extra arguments, and
checks idempotent six-document/18-chunk indexing and relevant vector retrieval.
