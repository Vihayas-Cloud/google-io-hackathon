import * as React from "react";
import {
  Tabs,
  TabsList,
  TabsTrigger,
  TabsContent,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Badge,
} from "@vihayas-cloud/ui";
import { CodeIcon, NetworkIcon, BarChart3Icon, DollarSignIcon, TrendingDownIcon, RocketIcon } from "lucide-react";
import { toast } from "sonner";
import type { SVGProps } from "react";
import Aws from "@thesvg/react/aws";
import AzureAzureA from "@thesvg/react/azure-azure-a";
import GoogleCloud from "@thesvg/react/google-cloud";
import mermaid from "mermaid";
import type { CostEstimate, CostComparison, ProviderCostEstimate } from "../lib/api";

mermaid.initialize({ startOnLoad: false, theme: "neutral" });

type SvgIcon = React.ForwardRefExoticComponent<
  SVGProps<SVGSVGElement> & React.RefAttributes<SVGSVGElement>
>;

const PROVIDER_ICONS: Record<string, SvgIcon> = {
  aws: Aws,
  azure: AzureAzureA,
  gcp: GoogleCloud,
};

const PROVIDER_LABELS: Record<string, string> = {
  aws: "Amazon Web Services",
  gcp: "Google Cloud",
  azure: "Microsoft Azure",
};

interface OutputPanelProps {
  clusterJson: Record<string, unknown> | null;
  diagram: string | null;
  costEstimate: CostEstimate | null;
  costComparison: CostComparison | null;
}

export function OutputPanel({ clusterJson, diagram, costEstimate, costComparison }: OutputPanelProps) {
  const hasCompare = costEstimate !== null || costComparison !== null;

  return (
    <div className="flex flex-col h-full p-4">
      <Tabs defaultValue="json" className="flex-1 min-h-0 flex flex-col">
        <TabsList className="shrink-0">
          <TabsTrigger value="json">
            <CodeIcon className="h-3.5 w-3.5 mr-1.5" />
            cluster.json
          </TabsTrigger>
          <TabsTrigger value="diagram">
            <NetworkIcon className="h-3.5 w-3.5 mr-1.5" />
            Diagram
          </TabsTrigger>
          <TabsTrigger value="compare" disabled={!hasCompare}>
            <BarChart3Icon className="h-3.5 w-3.5 mr-1.5" />
            Compare
          </TabsTrigger>
        </TabsList>

        <div className="flex-1 min-h-0 relative mt-2">
          <TabsContent
            value="json"
            className="absolute inset-0 overflow-auto m-0 data-[state=inactive]:hidden"
          >
            <JsonViewer json={clusterJson} />
          </TabsContent>

          <TabsContent
            value="diagram"
            className="absolute inset-0 overflow-auto m-0 data-[state=inactive]:hidden"
          >
            <MermaidDiagram definition={diagram} />
          </TabsContent>

          <TabsContent
            value="compare"
            className="absolute inset-0 overflow-y-auto m-0 data-[state=inactive]:hidden"
          >
            <PricingTab estimate={costEstimate} comparison={costComparison} />
          </TabsContent>
        </div>
      </Tabs>
    </div>
  );
}

// ─── JSON viewer ─────────────────────────────────────────────────────────────

function JsonViewer({ json }: { json: Record<string, unknown> | null }) {
  if (!json) {
    return (
      <div className="h-full flex items-center justify-center text-muted-foreground text-sm">
        cluster.json will appear here once generated
      </div>
    );
  }
  return (
    <div className="text-xs font-mono bg-muted rounded-lg p-4 overflow-auto h-full leading-relaxed">
      <JsonNode data={json} depth={0} />
    </div>
  );
}

function JsonNode({ data, depth = 0 }: { data: unknown; depth?: number }) {
  const [collapsed, setCollapsed] = React.useState(depth > 1);

  if (data === null) return <span className="text-rose-500">null</span>;
  if (typeof data === "boolean")
    return <span className="text-violet-500 dark:text-violet-400">{String(data)}</span>;
  if (typeof data === "number")
    return <span className="text-amber-600 dark:text-amber-400">{data}</span>;
  if (typeof data === "string")
    return <span className="text-emerald-600 dark:text-emerald-400">"{data}"</span>;

  if (Array.isArray(data)) {
    if (data.length === 0) return <span className="text-muted-foreground">[]</span>;
    return (
      <span>
        <button
          onClick={() => setCollapsed((c) => !c)}
          className="text-muted-foreground hover:text-foreground w-3 inline-block text-center"
          aria-label={collapsed ? "expand" : "collapse"}
        >
          {collapsed ? "▶" : "▼"}
        </button>
        {collapsed ? (
          <span
            className="text-muted-foreground cursor-pointer hover:text-foreground ml-0.5"
            onClick={() => setCollapsed(false)}
          >
            [{data.length} items]
          </span>
        ) : (
          <>
            <span className="text-muted-foreground">[</span>
            <div className="ml-4">
              {data.map((item, i) => (
                <div key={i}>
                  <JsonNode data={item} depth={depth + 1} />
                  {i < data.length - 1 && <span className="text-muted-foreground">,</span>}
                </div>
              ))}
            </div>
            <span className="text-muted-foreground">]</span>
          </>
        )}
      </span>
    );
  }

  if (typeof data === "object") {
    const entries = Object.entries(data as Record<string, unknown>);
    if (entries.length === 0) return <span className="text-muted-foreground">{"{}"}</span>;
    return (
      <span>
        <button
          onClick={() => setCollapsed((c) => !c)}
          className="text-muted-foreground hover:text-foreground w-3 inline-block text-center"
          aria-label={collapsed ? "expand" : "collapse"}
        >
          {collapsed ? "▶" : "▼"}
        </button>
        {collapsed ? (
          <span
            className="text-muted-foreground cursor-pointer hover:text-foreground ml-0.5"
            onClick={() => setCollapsed(false)}
          >
            {"{"}
            {entries.length} keys{"}"}
          </span>
        ) : (
          <>
            <span className="text-muted-foreground">{"{"}</span>
            <div className="ml-4">
              {entries.map(([key, value], i) => (
                <div key={key}>
                  <span className="text-sky-600 dark:text-sky-400">"{key}"</span>
                  <span className="text-muted-foreground">: </span>
                  <JsonNode data={value} depth={depth + 1} />
                  {i < entries.length - 1 && <span className="text-muted-foreground">,</span>}
                </div>
              ))}
            </div>
            <span className="text-muted-foreground">{"}"}</span>
          </>
        )}
      </span>
    );
  }

  return <span>{String(data)}</span>;
}

// ─── Mermaid diagram ─────────────────────────────────────────────────────────

let mermaidCounter = 0;

function MermaidDiagram({ definition }: { definition: string | null }) {
  const containerRef = React.useRef<HTMLDivElement>(null);
  const [renderError, setRenderError] = React.useState(false);

  React.useEffect(() => {
    if (!definition || !containerRef.current) return;
    console.log("[MermaidDiagram] incoming definition:\n", definition);
    setRenderError(false);
    const id = `mermaid-svg-${++mermaidCounter}`;
    mermaid
      .render(id, definition)
      .then(({ svg }) => {
        console.log("[MermaidDiagram] render succeeded");
        if (containerRef.current) containerRef.current.innerHTML = svg;
      })
      .catch((err) => {
        console.error("[MermaidDiagram] render error:", err);
        setRenderError(true);
      });
  }, [definition]);

  if (!definition) {
    return (
      <div className="h-full flex items-center justify-center text-muted-foreground text-sm">
        Architecture diagram will appear here once generated
      </div>
    );
  }

  if (renderError) {
    return (
      <div className="h-full flex items-center justify-center text-destructive text-sm">
        Failed to render diagram
      </div>
    );
  }

  return (
    <div
      ref={containerRef}
      className="flex items-start justify-center p-4 h-full overflow-auto"
    />
  );
}

// ─── Pricing / Compare tab ────────────────────────────────────────────────────

function PricingTab({
  estimate,
  comparison,
}: {
  estimate: CostEstimate | null;
  comparison: CostComparison | null;
}) {
  if (!estimate && !comparison) {
    return (
      <div className="h-full flex items-center justify-center text-muted-foreground text-sm">
        Pricing details will appear here once the cluster is generated
      </div>
    );
  }

  return (
    <div className="space-y-5 p-1 pb-4">
      {/* Current estimate breakdown */}
      {estimate && <EstimateBreakdown estimate={estimate} />}

      {/* Cross-provider comparison */}
      {comparison && (
        <section className="space-y-3">
          <h3 className="text-sm font-semibold flex items-center gap-1.5">
            <BarChart3Icon className="h-4 w-4 text-primary" />
            Provider Comparison
          </h3>
          <ProviderCompareGrid comparison={comparison} />
        </section>
      )}
    </div>
  );
}

function EstimateBreakdown({ estimate }: { estimate: CostEstimate }) {
  const Icon = PROVIDER_ICONS[estimate.provider];
  const providerLabel = PROVIDER_LABELS[estimate.provider] ?? estimate.provider.toUpperCase();

  return (
    <section className="space-y-3">
      <div className="flex items-baseline justify-between">
        <h3 className="text-sm font-semibold flex items-center gap-1.5">
          <DollarSignIcon className="h-4 w-4 text-primary" />
          Current Estimate
          {Icon && <Icon width={16} height={16} className="ml-1" />}
          <span className="font-normal text-muted-foreground">{providerLabel}</span>
          {estimate.region && (
            <span className="text-xs font-mono text-muted-foreground">· {estimate.region}</span>
          )}
        </h3>
        <span className="text-xl font-bold tabular-nums">
          ${estimate.total_monthly_usd.toFixed(2)}
          <span className="text-xs font-normal text-muted-foreground ml-1">/mo</span>
        </span>
      </div>

      <Card>
        <CardContent className="px-4 py-3 space-y-2">
          {estimate.breakdown.map((item, i) => (
            <div key={i} className="flex items-center justify-between gap-3 text-xs">
              <div className="min-w-0">
                <span className="font-medium text-foreground">{item.resource}</span>
                {item.instance && (
                  <span className="ml-1.5 font-mono text-muted-foreground">{item.instance}</span>
                )}
                {item.nodes && (
                  <span className="ml-1 text-muted-foreground">×{item.nodes}</span>
                )}
              </div>
              <div className="flex items-center gap-1.5 shrink-0">
                <Badge
                  variant={item.source === "real" ? "default" : "secondary"}
                  className="text-[10px] h-4 px-1.5"
                >
                  {item.source}
                </Badge>
                <span className="font-semibold tabular-nums w-14 text-right">
                  ${item.monthly_usd.toFixed(2)}
                </span>
              </div>
            </div>
          ))}

          <div className="flex justify-between items-center pt-2 border-t border-border text-xs font-semibold">
            <span>Total</span>
            <span className="tabular-nums">${estimate.total_monthly_usd.toFixed(2)}/mo</span>
          </div>
        </CardContent>
      </Card>

      <p className="text-[11px] text-muted-foreground">{estimate.note}</p>
    </section>
  );
}

function ProviderCompareGrid({ comparison }: { comparison: CostComparison }) {
  const sorted = [...comparison.providers].sort(
    (a, b) => a.total_monthly_usd - b.total_monthly_usd,
  );
  const maxCost = Math.max(...sorted.map((p) => p.total_monthly_usd));
  const minCost = sorted[0]?.total_monthly_usd ?? 0;

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-3 gap-3">
        {sorted.map((p) => (
          <ProviderCard
            key={p.provider}
            estimate={p}
            maxCost={maxCost}
            isCheapest={p.total_monthly_usd === minCost}
          />
        ))}
      </div>
      <p className="text-[11px] text-muted-foreground">{comparison.note}</p>
    </div>
  );
}

function ProviderCard({
  estimate,
  maxCost,
  isCheapest,
}: {
  estimate: ProviderCostEstimate;
  maxCost: number;
  isCheapest: boolean;
}) {
  const Icon = PROVIDER_ICONS[estimate.provider];
  const label = PROVIDER_LABELS[estimate.provider] ?? estimate.provider.toUpperCase();
  const barPct = maxCost > 0 ? (estimate.total_monthly_usd / maxCost) * 100 : 0;

  return (
    <Card className={isCheapest ? "ring-2 ring-primary/40" : undefined}>
      <CardHeader className="pb-2 pt-3 px-4">
        <div className="flex items-start justify-between mb-1 gap-1">
          <div className="flex items-center gap-1.5 min-w-0">
            {Icon && <Icon width={18} height={18} className="shrink-0" />}
            <div className="min-w-0">
              <div className="text-xs font-medium text-foreground truncate">{label}</div>
              <div className="text-[10px] text-muted-foreground font-mono truncate">{estimate.region}</div>
            </div>
          </div>
          {isCheapest && (
            <Badge variant="default" className="text-[10px] h-4 px-1.5 gap-0.5 shrink-0">
              <TrendingDownIcon className="h-2.5 w-2.5" />
              Best
            </Badge>
          )}
        </div>
        <CardTitle className="text-xl font-bold tabular-nums">
          ${estimate.total_monthly_usd.toFixed(0)}
          <span className="text-xs font-normal text-muted-foreground">/mo</span>
        </CardTitle>
        <div className="h-1.5 rounded-full bg-muted overflow-hidden mt-1.5">
          <div
            className="h-full rounded-full bg-primary transition-all duration-500"
            style={{ width: `${barPct}%` }}
          />
        </div>
      </CardHeader>
      <CardContent className="px-4 pb-3 space-y-1">
        {estimate.breakdown.map((item, i) => (
          <div key={i} className="flex items-center justify-between text-xs gap-1">
            <div className="min-w-0">
              <div className="text-muted-foreground truncate">{item.resource}</div>
              {item.instance && (
                <div className="font-mono text-[10px] text-muted-foreground/70 truncate">{item.instance}{item.nodes ? ` ×${item.nodes}` : ""}</div>
              )}
            </div>
            <div className="flex items-center gap-1 shrink-0">
              <Badge
                variant={item.source === "real" ? "default" : "secondary"}
                className="text-[10px] h-3.5 px-1"
              >
                {item.source === "real" ? "live" : "est"}
              </Badge>
              <span className="font-medium tabular-nums">${item.monthly_usd.toFixed(0)}</span>
            </div>
          </div>
        ))}
        <div className="pt-2 border-t border-border mt-1">
          <button
            onClick={() =>
              toast("🚀 Coming soon!", {
                description: `One-click deployment to ${label} is on our roadmap. For now, enjoy the estimate and dream big.`,
              })
            }
            className="w-full flex items-center justify-center gap-1.5 text-xs font-medium rounded-md border border-border px-3 py-1.5 hover:bg-muted transition-colors"
          >
            <RocketIcon className="h-3 w-3" />
            Deploy on {label}
          </button>
        </div>
      </CardContent>
    </Card>
  );
}
