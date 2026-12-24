export interface ChunkCitation {
  chunk_id: string;
  source: string;
  page: number;
  score: number;
  content: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: ChunkCitation[];
  latencyMs?: number;
  ttftMs?: number;
}

export type StreamStatus = "idle" | "searching" | "streaming" | "done" | "error";
