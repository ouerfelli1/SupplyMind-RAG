"use client";

import React, { useRef, useState } from "react";
import SourceDrawer from "@/components/SourceDrawer";
import { ChatMessage, ChunkCitation, StreamStatus } from "@/types/rag";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const SUGGESTED_QUESTIONS = [
  "Qui paie les 4 250 EUR de surestaries dans l'incident CAPA-2026-09 ?",
  "Quel taux OTIF minimal est exigé pour un fournisseur Tier-1 selon ISO 9001 ?",
  "Quelle est la différence de transfert de risque entre FOB et CIF ?",
];

export default function SupplyMindChatPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [category, setCategory] = useState<string>("");
  const [status, setStatus] = useState<StreamStatus>("idle");
  const [selectedCitation, setSelectedCitation] = useState<ChunkCitation | null>(null);
  const [metrics, setMetrics] = useState({ lastTtft: 0, lastTotal: 0, avgScore: 0 });
  const abortControllerRef = useRef<AbortController | null>(null);

  const stopGeneration = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
      setStatus("done");
    }
  };

  const sendMessage = async (questionText?: string) => {
    const query = (questionText ?? input).trim();
    if (!query || status === "searching" || status === "streaming") return;

    setInput("");
    setStatus("searching");

    const userMsg: ChatMessage = { id: crypto.randomUUID(), role: "user", content: query };
    const assistantId = crypto.randomUUID();
    const assistantMsg: ChatMessage = { id: assistantId, role: "assistant", content: "", citations: [] };

    setMessages((prev) => [...prev, userMsg, assistantMsg]);

    const controller = new AbortController();
    abortControllerRef.current = controller;
    const t0 = performance.now();
    let ttft = 0;

    try {
      const response = await fetch(`${API_URL}/api/v1/chat/stream`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, top_k: 4, filters: category ? { category } : null }),
        signal: controller.signal,
      });

      if (!response.ok || !response.body) throw new Error(`HTTP ${response.status}`);

      const reader = response.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buffer = "";
      let currentEvent = "message";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";

        for (const rawLine of lines) {
          const line = rawLine.trim();
          if (line.startsWith("event:")) {
            currentEvent = line.slice(6).trim();
          } else if (line.startsWith("data:")) {
            const payloadStr = line.slice(5).trim();
            if (!payloadStr) continue;
            const parsed = JSON.parse(payloadStr);

            if (currentEvent === "sources") {
              const citations: ChunkCitation[] = parsed;
              const avg = citations.length > 0
                ? Math.round((citations.reduce((acc, c) => acc + c.score, 0) / citations.length) * 100)
                : 0;
              setMetrics((m) => ({ ...m, avgScore: avg }));
              setMessages((prev) => prev.map((m) => (m.id === assistantId ? { ...m, citations } : m)));
            } else if (currentEvent === "token") {
              if (ttft === 0) {
                ttft = Math.round(performance.now() - t0);
                setStatus("streaming");
              }
              setMessages((prev) =>
                prev.map((m) => (m.id === assistantId ? { ...m, content: m.content + parsed.token } : m))
              );
            } else if (currentEvent === "done") {
              const totalMs = Math.round(performance.now() - t0);
              setMetrics((m) => ({ ...m, lastTtft: ttft || totalMs, lastTotal: totalMs }));
              setMessages((prev) =>
                prev.map((m) => (m.id === assistantId ? { ...m, latencyMs: totalMs, ttftMs: ttft } : m))
              );
              setStatus("done");
            }
          }
        }
      }
    } catch (err: unknown) {
      if ((err as Error).name !== "AbortError") {
        setStatus("error");
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId ? { ...m, content: "Erreur de communication avec l'API." } : m
          )
        );
      }
    } finally {
      abortControllerRef.current = null;
    }
  };
  return (
    <div className="flex min-h-screen flex-col bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white px-6 py-4 shadow-sm">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <span className="h-3 w-3 rounded-full bg-emerald-500"></span>
              <h1 className="text-xl font-bold tracking-tight text-slate-900">SupplyMind-RAG</h1>
              <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
                Hybrid RRF + Cross-Encoder
              </span>
            </div>
            <p className="text-xs text-slate-500">
              Copilote d&apos;Audit Qualité ISO 9001:2015, Incoterms 2020 &amp; Fiches CAPA
            </p>
          </div>

          <div className="flex gap-4 text-xs">
            <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5">
              <span className="text-slate-500">TTFT : </span>
              <span className="font-mono font-bold text-blue-700">{metrics.lastTtft} ms</span>
            </div>
            <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5">
              <span className="text-slate-500">Latence E2E : </span>
              <span className="font-mono font-bold text-slate-800">{metrics.lastTotal} ms</span>
            </div>
            <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5">
              <span className="text-slate-500">Confiance Top-K : </span>
              <span className="font-mono font-bold text-emerald-700">{metrics.avgScore} %</span>
            </div>
          </div>
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col p-6">
        <div className="mb-4 flex items-center justify-between">
          <label className="flex items-center gap-2 text-xs font-medium text-slate-600">
            Filtrer le corpus :
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-800"
            >
              <option value="">Tous les référentiels (Hybride Global)</option>
              <option value="norme_iso">Norme Qualité ISO 9001:2015</option>
              <option value="incoterms_douane">Incoterms 2020 ICC</option>
              <option value="incident_capa">Rapports d&apos;Incidents CAPA</option>
            </select>
          </label>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          {messages.length === 0 ? (
            <div className="py-10 text-center">
              <h2 className="text-lg font-semibold text-slate-800">
                Posez une question d&apos;audit Supply Chain ou Qualité
              </h2>
              <p className="mt-1 text-sm text-slate-500">
                Chaque réponse est générée en streaming temps réel avec ses extraits documentaires certifiés.
              </p>
              <div className="mt-6 flex flex-wrap justify-center gap-2">
                {SUGGESTED_QUESTIONS.map((q) => (
                  <button
                    key={q}
                    onClick={() => sendMessage(q)}
                    className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-2 text-left text-xs text-slate-700 hover:border-blue-400 hover:bg-blue-50"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((msg) => (
              <div key={msg.id} className={`flex flex-col ${msg.role === "user" ? "items-end" : "items-start"}`}>
                <div
                  className={`max-w-3xl rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                    msg.role === "user"
                      ? "bg-blue-600 text-white"
                      : "border border-slate-200 bg-slate-50 text-slate-800"
                  }`}
                >
                  <div className="whitespace-pre-wrap">
                    {msg.content}
                    {msg.role === "assistant" && status === "streaming" && (
                      <span className="ml-1 inline-block h-4 w-2 animate-pulse bg-blue-600" />
                    )}
                  </div>

                  {msg.citations && msg.citations.length > 0 && (
                    <div className="mt-3 border-t border-slate-200 pt-2.5">
                      <p className="mb-1.5 text-[11px] font-semibold uppercase text-slate-500">
                        Citations vérifiées (cliquer pour inspecter) :
                      </p>
                      <div className="flex flex-wrap gap-1.5">
                        {msg.citations.map((cit, idx) => (
                          <button
                            key={cit.chunk_id}
                            onClick={() => setSelectedCitation(cit)}
                            className="rounded-lg border border-blue-200 bg-white px-2.5 py-1 text-xs font-medium text-blue-700 shadow-sm hover:bg-blue-50"
                          >
                            [{idx + 1}] {cit.source} ({Math.round(cit.score * 100)}%)
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            ))
          )}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage();
          }}
          className="mt-4 flex gap-3"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ex: Quelles sont les obligations douanières sous Incoterm DDP ?"
            className="flex-1 rounded-xl border border-slate-300 bg-white px-4 py-3 text-sm shadow-sm focus:border-blue-500 focus:outline-none"
          />
          {status === "searching" || status === "streaming" ? (
            <button
              type="button"
              onClick={stopGeneration}
              className="rounded-xl bg-rose-600 px-5 py-3 text-sm font-semibold text-white hover:bg-rose-700"
            >
              Stop ■
            </button>
          ) : (
            <button
              type="submit"
              className="rounded-xl bg-blue-600 px-6 py-3 text-sm font-semibold text-white hover:bg-blue-700"
            >
              Envoyer
            </button>
          )}
        </form>
      </main>

      <SourceDrawer citation={selectedCitation} onClose={() => setSelectedCitation(null)} />
    </div>
  );
}
