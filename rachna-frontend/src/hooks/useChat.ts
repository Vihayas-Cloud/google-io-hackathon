import * as React from "react";
import { streamChat, deleteSession, generateSessionId } from "../lib/api";
import type { CostEstimate, CostComparison } from "../lib/api";

export interface ToolCallInfo {
  id: string;
  name: string;
  args?: Record<string, unknown>;
  completed: boolean;
}

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  toolCalls: ToolCallInfo[];
  streaming: boolean;
}

export function useChat() {
  const [sessionId] = React.useState(() => generateSessionId());
  const [messages, setMessages] = React.useState<Message[]>([]);
  const [clusterJson, setClusterJson] = React.useState<Record<string, unknown> | null>(null);
  const [diagram, setDiagram] = React.useState<string | null>(null);
  const [costEstimate, setCostEstimate] = React.useState<CostEstimate | null>(null);
  const [costComparison, setCostComparison] = React.useState<CostComparison | null>(null);
  const [isStreaming, setIsStreaming] = React.useState(false);

  function pushUserMessage(content: string) {
    setMessages((prev) => [
      ...prev,
      { id: crypto.randomUUID(), role: "user", content, toolCalls: [], streaming: false },
    ]);
  }

  function pushAssistantMessage(): string {
    const id = crypto.randomUUID();
    setMessages((prev) => [
      ...prev,
      { id, role: "assistant", content: "", toolCalls: [], streaming: true },
    ]);
    return id;
  }

  function appendText(msgId: string, delta: string) {
    setMessages((prev) =>
      prev.map((m) => (m.id === msgId ? { ...m, content: m.content + delta } : m)),
    );
  }

  function appendToolCall(msgId: string, name: string, args?: Record<string, unknown>) {
    setMessages((prev) =>
      prev.map((m) =>
        m.id === msgId
          ? { ...m, toolCalls: [...m.toolCalls, { id: crypto.randomUUID(), name, args, completed: false }] }
          : m,
      ),
    );
  }

  function completeToolCall(msgId: string, name: string) {
    setMessages((prev) =>
      prev.map((m) => {
        if (m.id !== msgId) return m;
        // mark the last incomplete tool call with this name as done
        let marked = false;
        const updated = [...m.toolCalls].reverse().map((tc) => {
          if (!marked && tc.name === name && !tc.completed) {
            marked = true;
            return { ...tc, completed: true };
          }
          return tc;
        });
        return { ...m, toolCalls: updated.reverse() };
      }),
    );
  }

  function finalizeMessage(msgId: string) {
    setMessages((prev) =>
      prev.map((m) => (m.id === msgId ? { ...m, streaming: false } : m)),
    );
  }

  async function sendMessage(text: string) {
    if (isStreaming || !text.trim()) return;
    setIsStreaming(true);
    pushUserMessage(text);
    const assistantId = pushAssistantMessage();

    try {
      for await (const event of streamChat(sessionId, text)) {
        switch (event.type) {
          case "text":
            appendText(assistantId, event.delta);
            break;
          case "tool_call":
            appendToolCall(assistantId, event.name, event.args);
            break;
          case "tool_result":
            completeToolCall(assistantId, event.name);
            break;
          case "cluster_json":
            setClusterJson(event.data);
            break;
          case "diagram":
            setDiagram(event.data);
            break;
          case "cost_estimate":
            console.log("[useChat] cost_estimate received:", JSON.stringify(event.data, null, 2));
            setCostEstimate(event.data);
            break;
          case "cost_comparison":
            console.log("[useChat] cost_comparison received:", JSON.stringify(event.data, null, 2));
            setCostComparison(event.data);
            break;
          case "error":
            appendText(assistantId, event.message);
            break;
        }
      }
    } catch (err) {
      appendText(assistantId, `Connection error: ${String(err)}`);
    } finally {
      finalizeMessage(assistantId);
      setIsStreaming(false);
    }
  }

  async function startOver() {
    await deleteSession(sessionId).catch(() => {});
    setMessages([]);
    setClusterJson(null);
    setDiagram(null);
    setCostEstimate(null);
    setCostComparison(null);
  }

  return {
    messages,
    clusterJson,
    diagram,
    costEstimate,
    costComparison,
    isStreaming,
    sendMessage,
    startOver,
  };
}
