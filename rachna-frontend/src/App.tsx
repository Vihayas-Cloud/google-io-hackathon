import * as React from "react";
import { Separator, Toaster } from "@vihayas-cloud/ui";
import vihaLightIcon from "@vihayas-cloud/icons/assets/logos/viha-light-banner.svg";
import vihaDarkIcon from "@vihayas-cloud/icons/assets/logos/viha-dark-banner.svg";
import rachnaLightIcon from "@vihayas-cloud/icons/assets/products/rachna-light.svg";
import rachnaDarkIcon from "@vihayas-cloud/icons/assets/products/rachna-dark.svg";
import { Chat } from "./components/Chat";
import { OutputPanel } from "./components/OutputPanel";
import { useChat } from "./hooks/useChat";

export default function App() {
  const { messages, clusterJson, diagram, costEstimate, costComparison, isStreaming, sendMessage, startOver } =
    useChat();

  const [isChatFocused, setIsChatFocused] = React.useState(false);

  return (
    <div className="flex flex-col h-screen bg-background text-foreground">
      <Toaster position="bottom-right" richColors />

      <header className="border-b border-border bg-background/80 backdrop-blur-sm shrink-0 z-10">
        <div className="px-4 h-14 flex items-center">
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2">
              <img src={vihaLightIcon} className="h-7 w-auto dark:hidden" aria-hidden />
              <img src={vihaDarkIcon} className="h-7 w-auto hidden dark:block" aria-hidden />
              <div className="w-0.5 h-8 bg-border shrink-0" />
              <img src={rachnaLightIcon} className="h-7 w-7 dark:hidden" aria-hidden />
              <img src={rachnaDarkIcon} className="h-7 w-7 hidden dark:block" aria-hidden />
              <span className="font-semibold text-lg tracking-tight">Rachna</span>
            </div>
            <Separator orientation="vertical" className="h-5" />
            <span className="text-sm text-muted-foreground">AI Infrastructure Design Agent</span>
          </div>
        </div>
      </header>

      <main className="flex-1 min-h-0 flex overflow-hidden">
        {/* Chat pane — expands to 60% when user is typing */}
        <div
          className="border-r border-border flex flex-col min-h-0 shrink-0"
          style={{
            width: isChatFocused ? "60%" : "40%",
            transition: "width 0.3s ease",
          }}
        >
          <Chat
            messages={messages}
            isStreaming={isStreaming}
            onSend={sendMessage}
            onStartOver={startOver}
            onFocusChange={setIsChatFocused}
          />
        </div>

        {/* Output pane — fills remaining space */}
        <div className="flex-1 min-h-0 flex flex-col" style={{ minWidth: 0 }}>
          <OutputPanel
            clusterJson={clusterJson}
            diagram={diagram}
            costEstimate={costEstimate}
            costComparison={costComparison}
          />
        </div>
      </main>
    </div>
  );
}
