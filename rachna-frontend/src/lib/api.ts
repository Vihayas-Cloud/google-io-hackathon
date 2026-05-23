export interface CostBreakdownItem {
  resource: string;
  type: string;
  instance?: string;
  nodes?: number;
  monthly_usd: number;
  source: "real" | "estimate";
}

export interface CostEstimate {
  provider: "aws" | "gcp" | "azure";
  region: string;
  total_monthly_usd: number;
  note: string;
  breakdown: CostBreakdownItem[];
}

export interface ProviderCostEstimate {
  provider: "aws" | "gcp" | "azure";
  region: string;
  total_monthly_usd: number;
  breakdown: CostBreakdownItem[];
}

export interface CostComparison {
  providers: ProviderCostEstimate[];
  note: string;
}

export type ChatEvent =
  | { type: "text"; delta: string }
  | { type: "tool_call"; name: string; args: Record<string, unknown> }
  | { type: "tool_result"; name: string; result: unknown }
  | { type: "cluster_json"; data: Record<string, unknown> }
  | { type: "diagram"; data: string }
  | { type: "cost_estimate"; data: CostEstimate }
  | { type: "cost_comparison"; data: CostComparison }
  | { type: "done" }
  | { type: "error"; message: string };

export function generateSessionId(): string {
  return crypto.randomUUID();
}

export async function* streamChat(
  sessionId: string,
  message: string,
): AsyncGenerator<ChatEvent> {
  const response = await fetch("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, message }),
  });

  if (!response.ok || !response.body) {
    throw new Error(`HTTP ${response.status}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() ?? "";

      for (const line of lines) {
        const trimmed = line.trim();
        if (!trimmed) continue;
        try {
          yield JSON.parse(trimmed) as ChatEvent;
        } catch {
          // skip malformed lines
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}

export async function deleteSession(sessionId: string): Promise<void> {
  await fetch(`/session/${sessionId}`, { method: "DELETE" });
}
