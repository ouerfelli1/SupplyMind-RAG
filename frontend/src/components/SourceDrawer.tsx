"use client";

import React from "react";
import { ChunkCitation } from "@/types/rag";

interface SourceDrawerProps {
  citation: ChunkCitation | null;
  onClose: () => void;
}

export default function SourceDrawer({ citation, onClose }: SourceDrawerProps) {
  if (!citation) return null;

  const confidencePercent = Math.round(citation.score * 100);

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/40 backdrop-blur-sm">
      <div className="flex h-full w-full max-w-lg flex-col bg-white p-6 shadow-2xl">
        <div className="flex items-center justify-between border-b pb-4">
          <div>
            <span className="rounded bg-blue-100 px-2.5 py-0.5 text-xs font-semibold text-blue-800">
              Source Vérifiée
            </span>
            <h3 className="mt-1 text-lg font-bold text-slate-900">{citation.source}</h3>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg border border-slate-200 px-3 py-1.5 text-sm font-medium text-slate-600 hover:bg-slate-100"
          >
            Fermer ✕
          </button>
        </div>

        <div className="mt-4 grid grid-cols-3 gap-4 rounded-xl bg-slate-50 p-3 text-xs">
          <div>
            <p className="text-slate-500">Chunk ID</p>
            <p className="break-all font-mono font-semibold text-slate-800">{citation.chunk_id}</p>
          </div>
          <div>
            <p className="text-slate-500">Section / Page</p>
            <p className="font-semibold text-slate-800">Section {citation.page}</p>
          </div>
          <div>
            <p className="text-slate-500">Score Reranker</p>
            <p className="font-semibold text-emerald-700">{confidencePercent} %</p>
          </div>
        </div>

        <div className="mt-5 flex-1 overflow-y-auto">
          <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
            Extrait documentaire exact
          </p>
          <div className="whitespace-pre-wrap rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm leading-relaxed text-slate-800">
            {citation.content}
          </div>
        </div>
      </div>
    </div>
  );
}
