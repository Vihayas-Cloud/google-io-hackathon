import * as React from "react";
import { Button, Textarea } from "@vihayas-cloud/ui";
import { SendIcon, Loader2Icon, RotateCcwIcon, CheckIcon, LoaderIcon } from "lucide-react";
import type { Message, ToolCallInfo } from "../hooks/useChat";
import { MarkdownContent } from "./MarkdownContent";

const TOOL_LABELS: Record<string, string> = {
  search_vm_instances: "Searching VM instances",
  get_vm_pricing: "Fetching VM pricing",
  get_supported_regions: "Loading supported regions",
  submit_cluster_json: "Generating cluster config",
  estimate_costs: "Estimating costs",
  compare_provider_costs: "Comparing provider costs",
};

function toolSummary(name: string, args?: Record<string, unknown>): string {
  const parts: string[] = [];
  if (args?.provider) parts.push(String(args.provider).toUpperCase());
  if (args?.region) parts.push(String(args.region));
  if (args?.vcpus_min || args?.vcpus_max)
    parts.push(`${args.vcpus_min ?? ""}–${args.vcpus_max ?? "∞"} vCPU`);
  if (args?.instance_name) parts.push(String(args.instance_name));
  return parts.length ? parts.join(" · ") : name;
}

interface ChatProps {
  messages: Message[];
  isStreaming: boolean;
  onSend: (text: string) => void;
  onStartOver: () => void;
  onFocusChange: (focused: boolean) => void;
}

export function Chat({ messages, isStreaming, onSend, onStartOver, onFocusChange }: ChatProps) {
  const [input, setInput] = React.useState("");
  const scrollRef = React.useRef<HTMLDivElement>(null);

  React.useEffect(() => {
    const el = scrollRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages]);

  function handleSend() {
    if (!input.trim() || isStreaming) return;
    onSend(input.trim());
    setInput("");
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  return (
    <div className="flex flex-col h-full">
      <div ref={scrollRef} className="flex-1 overflow-y-auto p-4 space-y-3 min-h-0">
        {messages.length === 0 ? (
          <div className="flex items-center justify-center h-full">
            <p className="text-sm text-muted-foreground text-center px-6 leading-relaxed">
              Describe your infrastructure needs and Rachna will design it for you.
            </p>
          </div>
        ) : (
          messages.map((msg) => <MessageBubble key={msg.id} message={msg} />)
        )}
      </div>

      <div className="border-t border-border p-3 space-y-2 shrink-0">
        <div className="flex gap-2 items-end">
          <Textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            onFocus={() => onFocusChange(true)}
            onBlur={() => onFocusChange(false)}
            placeholder="Describe your infrastructure… (Enter to send)"
            className="resize-none min-h-[60px] max-h-[120px] overflow-y-auto flex-1"
            disabled={isStreaming}
          />
          <Button
            size="icon"
            onClick={handleSend}
            disabled={isStreaming || !input.trim()}
            className="shrink-0 mb-0.5"
          >
            {isStreaming ? (
              <Loader2Icon className="h-4 w-4 animate-spin" />
            ) : (
              <SendIcon className="h-4 w-4" />
            )}
          </Button>
        </div>
        {messages.length > 0 && (
          <Button
            variant="ghost"
            size="sm"
            className="w-full text-muted-foreground text-xs"
            onClick={onStartOver}
            disabled={isStreaming}
          >
            <RotateCcwIcon className="h-3 w-3 mr-1.5" />
            Start over
          </Button>
        )}
      </div>
    </div>
  );
}

function MessageBubble({ message }: { message: Message }) {
  const isUser = message.role === "user";
  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div className="max-w-[90%] space-y-1.5">
        {message.toolCalls.map((tc) => (
          <ToolCallPill key={tc.id} tc={tc} />
        ))}
        {(message.content || (message.streaming && message.toolCalls.length === 0)) && (
          <div
            className={`rounded-xl px-3 py-2 break-words ${
              isUser
                ? "bg-primary text-primary-foreground"
                : "bg-muted text-foreground"
            }`}
          >
            {isUser ? (
              <p className="text-sm whitespace-pre-wrap leading-relaxed">{message.content}</p>
            ) : message.content ? (
              <MarkdownContent content={message.content} />
            ) : (
              <span className="inline-flex gap-0.5 items-center h-5">
                <span className="w-1.5 h-1.5 rounded-full bg-current animate-bounce [animation-delay:0ms]" />
                <span className="w-1.5 h-1.5 rounded-full bg-current animate-bounce [animation-delay:150ms]" />
                <span className="w-1.5 h-1.5 rounded-full bg-current animate-bounce [animation-delay:300ms]" />
              </span>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

function ToolCallPill({ tc }: { tc: ToolCallInfo }) {
  const label = TOOL_LABELS[tc.name] ?? tc.name;
  const summary = toolSummary(tc.name, tc.args);
  return (
    <div className="flex items-center gap-2 text-xs bg-muted/60 border border-border/60 rounded-lg px-3 py-2">
      <span className="shrink-0">
        {tc.completed ? (
          <CheckIcon className="h-3.5 w-3.5 text-primary" />
        ) : (
          <LoaderIcon className="h-3.5 w-3.5 text-muted-foreground animate-spin" />
        )}
      </span>
      <div className="min-w-0">
        <span className="font-medium text-foreground">{label}</span>
        {summary !== tc.name && (
          <span className="ml-1.5 text-muted-foreground font-mono truncate">{summary}</span>
        )}
      </div>
    </div>
  );
}
