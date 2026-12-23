"use client";

import { FormEvent, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Bot, BookOpen, Database, Send } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/noc";
import { PageTitle, Status } from "./common";

export type AssistantResult = {
  session_id: number;
  answer: string;
  route: "live" | "documentation" | "mixed";
  mode: "openai" | "local_grounded";
  tools: { name: string; arguments: Record<string, unknown> }[];
  sources: {
    document_id: number;
    title: string;
    section: string;
    score: number;
    content: string;
  }[];
};

const examples = [
  "What happened?",
  "What devices are currently down?",
  "What are the current critical alarms?",
  "How do I troubleshoot high CPU?",
  "What happened to the Jeddah site and what should I investigate?",
];

export function Assistant() {
  const search = useSearchParams();
  const [question, setQuestion] = useState("What happened?");
  const [result, setResult] = useState<AssistantResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(event?: FormEvent) {
    event?.preventDefault();
    if (question.trim().length < 2) return;
    setBusy(true);
    setError("");
    try {
      setResult(
        await api<AssistantResult>("assistant/query", undefined, {
          question: question.trim(),
          context: {
            page: search.get("from") || "/assistant",
            device_id: search.get("device_id")
              ? Number(search.get("device_id"))
              : null,
            site_id: search.get("site_id")
              ? Number(search.get("site_id"))
              : null,
            visible_metrics: {},
            filters: Object.fromEntries(search.entries()),
          },
        }),
      );
    } catch (reason) {
      setError(
        reason instanceof Error ? reason.message : "Assistant unavailable",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="space-y-6">
      <PageTitle
        title="AI Assistant"
        description="Ask about current synthetic network state and fictional NOC runbooks."
      />
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_360px]">
        <section className="overflow-hidden rounded-xl border bg-card">
          <div className="border-b p-5">
            <div className="flex items-center gap-3">
              <span className="rounded-lg border border-primary/25 bg-primary/10 p-2">
                <Bot className="size-5 text-primary" />
              </span>
              <div>
                <h2 className="font-semibold">Grounded NOC assistant</h2>
                <p className="text-xs text-muted-foreground">
                  Read-only live tools · pgvector runbooks · synthetic data
                </p>
              </div>
            </div>
          </div>
          <div className="min-h-80 p-5">
            {!result ? (
              <div className="rounded-lg border border-dashed p-8 text-center text-sm text-muted-foreground">
                Trigger a demo incident, then ask what happened. Grounding
                evidence will appear with the answer.
              </div>
            ) : (
              <div className="space-y-4">
                <div className="flex flex-wrap gap-2">
                  <Status value={result.route} />
                  <span className="rounded-full border px-3 py-1 text-xs text-muted-foreground">
                    {result.mode === "openai"
                      ? "OpenAI response"
                      : "Local grounded response"}
                  </span>
                </div>
                <div className="whitespace-pre-wrap text-sm leading-7">
                  {result.answer}
                </div>
              </div>
            )}
          </div>
          <form className="border-t p-5" onSubmit={submit}>
            <label
              className="text-xs text-muted-foreground"
              htmlFor="assistant-question"
            >
              Ask the NOC assistant
            </label>
            <div className="mt-2 flex gap-2">
              <textarea
                id="assistant-question"
                className="noc-input min-h-20 flex-1 resize-y"
                value={question}
                maxLength={500}
                onChange={(event) => setQuestion(event.target.value)}
              />
              <Button
                className="self-end"
                disabled={busy || question.trim().length < 2}
                type="submit"
              >
                <Send className="size-4" />
                {busy ? "Checking…" : "Ask"}
              </Button>
            </div>
            {error && (
              <p className="mt-3 text-sm text-red-300" role="alert">
                {error}
              </p>
            )}
          </form>
        </section>
        <aside className="space-y-5">
          <section className="rounded-xl border bg-card p-5">
            <h2 className="mb-3 text-sm font-semibold">Demo questions</h2>
            <div className="space-y-2">
              {examples.map((example) => (
                <button
                  key={example}
                  type="button"
                  onClick={() => setQuestion(example)}
                  className="w-full rounded-md border px-3 py-2 text-left text-xs leading-5 text-muted-foreground hover:border-primary/30 hover:text-foreground"
                >
                  {example}
                </button>
              ))}
            </div>
          </section>
          <section className="rounded-xl border bg-card p-5">
            <h2 className="mb-4 text-sm font-semibold">Grounding</h2>
            {!result ? (
              <p className="text-xs text-muted-foreground">
                Tool calls and runbook citations appear after an answer.
              </p>
            ) : (
              <div className="space-y-5">
                <div>
                  <p className="mb-2 flex items-center gap-2 text-xs font-medium">
                    <Database className="size-3.5 text-primary" />
                    Live tools
                  </p>
                  {result.tools.length ? (
                    <ul className="space-y-1 text-xs text-muted-foreground">
                      {result.tools.map((tool, index) => (
                        <li
                          className="rounded border px-2 py-1.5 font-mono"
                          key={`${tool.name}-${index}`}
                        >
                          {tool.name}(
                          {Object.values(tool.arguments)
                            .filter(Boolean)
                            .join(", ")}
                          )
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-xs text-muted-foreground">
                      Documentation-only route
                    </p>
                  )}
                </div>
                <div>
                  <p className="mb-2 flex items-center gap-2 text-xs font-medium">
                    <BookOpen className="size-3.5 text-primary" />
                    Runbook sources
                  </p>
                  {result.sources.length ? (
                    <ol className="space-y-2 text-xs text-muted-foreground">
                      {result.sources.map((source, index) => (
                        <li
                          className="rounded border p-2"
                          key={`${source.document_id}-${source.section}`}
                        >
                          <span className="font-medium text-foreground">
                            [{index + 1}] {source.title}
                          </span>
                          <br />
                          {source.section} · relevance{" "}
                          {Math.round(source.score * 100)}%
                        </li>
                      ))}
                    </ol>
                  ) : (
                    <p className="text-xs text-muted-foreground">
                      Live-data route; no runbook needed.
                    </p>
                  )}
                </div>
              </div>
            )}
          </section>
        </aside>
      </div>
    </div>
  );
}
