# Rachna — AI Cloud Infrastructure Design Agent

> Built at Google I/O Hackathon 2026 · Vihayas Cloud Platform

Rachna is a conversational AI agent that designs production-ready cloud infrastructure from plain-English requirements. Describe what you're building; Rachna asks the right clarifying questions, then generates a validated IaC configuration, an architecture diagram, and a cross-provider cost comparison — all grounded in live pricing data.

---

## Demo

![Rachna demo flow](docs/demo.png)

1. **Chat** — Rachna interviews you about scale, resilience, compliance, and budget
2. **cluster.json** — a validated Vihayas IaC configuration appears in the output panel
3. **Diagram** — a Mermaid architecture diagram renders automatically
4. **Compare** — side-by-side cost estimates for AWS, GCP, and Azure

---

## What was built at the hackathon

### `rachna-agent/` — Python backend

| File | What it does |
|---|---|
| `agent/loop.py` | LiteLLM agentic tool-use loop; session management; streaming NDJSON events; loop guards (max 20 iterations, max 3 consecutive identical tool calls); friendly error mapping |
| `agent/prompts.py` | Three-phase system prompt: DISCOVERY → GENERATION → REFINEMENT. Guided by a senior principal cloud architect's question framework — derives answers from context, asks only for true information gaps |
| `tools/definitions.py` | 5 OpenAI-format tool schemas consumed by LiteLLM |
| `tools/handlers.py` | Tool name → async handler dispatch |
| `tools/sadhak_client.py` | Async httpx client for the Sadhak API (real VM catalog + pricing) |
| `tools/cost_estimator.py` | Real VM pricing via Sadhak; flat estimates for all other resource types (DB, cache, LB, object storage, file storage, DNS, serverless, etc.) across all three providers |
| `schema/cluster.py` | Pydantic v2 models mirroring `vihayas-schema` Go structs exactly — 18 resource types |
| `schema/diagram.py` | `generate_mermaid(cluster_json) → str` — VPC subgraphs, AZ nesting, correct edge routing |
| `api/routes.py` | FastAPI routes: `POST /chat` (streaming), `GET/DELETE /session/{id}` |

**The 5 agent tools:**

| Tool | What it does |
|---|---|
| `get_supported_regions` | Validates region codes against the live Sadhak catalog |
| `search_vm_instances` | Finds real instance types by vCPU/memory/optimization — the agent never invents instance names |
| `get_vm_pricing` | Fetches live on-demand hourly pricing for a specific instance |
| `submit_cluster_json` | Validates the config against Pydantic schema + generates the Mermaid diagram; agent self-corrects on validation errors |
| `compare_provider_costs` | Runs cost estimates for all three providers simultaneously — finds equivalent instances by vCPU/memory on each provider, fetches real Sadhak pricing for VMs, uses labelled estimates for managed services |

### `rachna-frontend/` — React frontend

| File | What it does |
|---|---|
| `src/App.tsx` | Split-pane layout; chat pane widens on focus |
| `src/components/Chat.tsx` | Message thread, tool-call pills, streaming text, error bubbles |
| `src/components/OutputPanel.tsx` | Three tabs: cluster.json viewer, Mermaid diagram, provider cost comparison cards |
| `src/hooks/useChat.ts` | Streaming NDJSON event consumer; session state |
| `src/lib/api.ts` | `streamChat()`, `deleteSession()`, TypeScript event types |

---

## Platform components used from before the hackathon

Rachna is built on top of the broader Vihayas platform. The following components were **not built at the hackathon** but are required to run the full system:

### Sadhak — Cloud Instance Catalog & Pricing

| Component | Repo | What it does |
|---|---|---|
| **sadhak-db** | `sadhak/sadhak-db` | PostgreSQL database containing VM instance specs and pricing for AWS, GCP, and Azure across all regions |
| **sadhak-ingestion** | `sadhak/sadhak-ingestion` | Data pipeline that populates `sadhak-db` by scraping and normalising instance data from cloud provider pricing APIs |
| **sadhak-api** | `sadhak-api/` | Go REST API that serves the instance catalog and pricing data. Rachna calls this at `GET /api/v1/vms`, `GET /api/v1/vms/{instance}/pricing`, and `GET /api/v1/regions` |

Rachna depends on a running `sadhak-api` instance pointing at a populated `sadhak-db`. Without it, VM cost estimates fall back to flat approximations.

### Vihayas UI — Component Library

| Component | Package | What it does |
|---|---|---|
| **vihayas-ui** | `@vihayas-cloud/ui` | Shared React component library (Tabs, Card, Badge, etc.) used throughout the frontend |
| **vihayas-icons** | `@vihayas-cloud/icons` | Icon set |
| **vihayas-tokens** | `@vihayas-cloud/tokens` | Design tokens (colours, spacing) |

### Vihayas Schema

| Component | Repo | What it does |
|---|---|---|
| **vihayas-schema** | `vihayas-schema/` | Go struct definitions for the Vihayas IaC format (`cluster.json`). The Pydantic models in `rachna-agent/schema/cluster.py` mirror these structs exactly — `vihayas-schema` is the authoritative source |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│  Browser                                                            │
│  ┌──────────────────┬───────────────────────────────────────────┐   │
│  │  Chat (React)    │  Output Panel (React)                     │   │
│  │                  │  ┌──────────┬───────────┬──────────────┐  │   │
│  │  message thread  │  │ JSON tab │ Diagram   │ Compare tab  │  │   │
│  │  tool-call pills │  │          │ (Mermaid) │ AWS/GCP/Az   │  │   │
│  │  input box       │  └──────────┴───────────┴──────────────┘  │   │
│  └──────────────────┴───────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
          │ POST /chat (NDJSON stream)
          ▼
┌─────────────────────────┐
│  rachna-agent           │
│  FastAPI + uvicorn      │
│                         │
│  Agent loop (LiteLLM)   │──── Gemini / Claude / any model
│  ├── get_supported_regions
│  ├── search_vm_instances ──┐
│  ├── get_vm_pricing      ──┤── GET sadhak-api:8080
│  ├── submit_cluster_json   │
│  └── compare_provider_costs┘
│                         │
│  schema validation      │
│  (Pydantic ← vihayas-schema)
│  Mermaid generation     │
└─────────────────────────┘
          │ HTTP
          ▼
┌─────────────────────────┐
│  sadhak-api (Go)        │
│  /api/v1/vms            │
│  /api/v1/vms/:id/pricing│
│  /api/v1/regions        │
└─────────────────────────┘
          │
          ▼
┌─────────────────────────┐
│  sadhak-db (Postgres)   │
│  populated by           │
│  sadhak-ingestion       │
└─────────────────────────┘
```

---

## Streaming event protocol

`POST /chat` returns a newline-delimited JSON stream:

```
{"type": "text",            "delta": "Sure, let me gather a few details..."}
{"type": "tool_call",       "name": "search_vm_instances", "args": {...}}
{"type": "tool_result",     "name": "search_vm_instances", "result": {...}}
{"type": "cluster_json",    "data": { ...full cluster.json... }}
{"type": "diagram",         "data": "graph TD\n  subgraph VPC..."}
{"type": "cost_estimate",   "data": {"provider": "aws", "region": "us-east-1", "total_monthly_usd": 312.40, ...}}
{"type": "cost_comparison", "data": {"providers": [...all three...], "note": "..."}}
{"type": "error",           "message": "Rate limit reached — please wait a moment."}
{"type": "done"}
```

---

## Tech stack

| Concern | Choice |
|---|---|
| LLM | LiteLLM — model configurable via `LLM_MODEL` env var; powered by Google Gemini at the hackathon |
| Agent loop | Custom `while True` in Python with iteration + repeat-tool guards |
| API | FastAPI + uvicorn |
| HTTP client | httpx (async) |
| Validation | Pydantic v2 |
| Frontend | Vite + React + TypeScript |
| UI components | `@vihayas-cloud/ui` |
| Diagrams | Mermaid.js (browser-rendered SVG) |
| Pricing data | Sadhak API (live Go service backed by Postgres) |

## Google AI products used

Rachna was built and demoed entirely on Google AI infrastructure:

| Product | How it's used |
|---|---|
| **Google Gemini 2.5 Flash (Antigravity)** | The LLM powering the agent loop — handles multi-turn conversation, tool-use planning, schema generation, and architecture reasoning |
| **Google AI Studio** | Used for API key management, model access, and live testing of prompts and tool-use flows during development |

The agent is model-agnostic via LiteLLM, but Gemini 2.5 Flash Antigravity was the model used at the hackathon — its long context window and strong tool-use capability made it well-suited for the multi-step infrastructure design workflow.

---

## Running locally

### Prerequisites

- Python 3.11+
- Node.js 20+
- A running `sadhak-api` instance (default: `http://localhost:8080`)
- An API key for your chosen LLM

### Backend

```bash
cd rachna-agent
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Edit .env — set LLM_MODEL and the matching API key (GEMINI_API_KEY, ANTHROPIC_API_KEY, etc.)

uvicorn main:app --reload --port 8000
```

> `.env` changes require a full restart — hot-reload does **not** pick them up.

### Frontend

```bash
cd rachna-frontend
npm install
npm run dev   # http://localhost:5173  — proxies /chat and /session to localhost:8000
```

### Supported LLM models (via LiteLLM)

```env
# Google Gemini (used at hackathon)
LLM_MODEL=gemini/gemini-2.5-flash-preview

# Anthropic Claude
LLM_MODEL=claude-sonnet-4-6

# OpenAI
LLM_MODEL=gpt-4o
```

Any model supported by LiteLLM works — no code changes required, just swap `LLM_MODEL`.

---

## Project structure

```
google-io-hackathon/
├── README.md
├── rachna-agent/               # Python backend
│   ├── main.py                 # FastAPI entry point (port 8000)
│   ├── requirements.txt
│   ├── .env.example
│   ├── agent/
│   │   ├── loop.py             # LiteLLM agent loop + session management
│   │   └── prompts.py          # System prompt — 3-phase behaviour + schema reference
│   ├── tools/
│   │   ├── definitions.py      # OpenAI-format tool schemas
│   │   ├── handlers.py         # Tool dispatch
│   │   ├── sadhak_client.py    # Async Sadhak API client
│   │   └── cost_estimator.py   # Cross-provider cost estimation
│   ├── schema/
│   │   ├── cluster.py          # Pydantic models (18 resource types)
│   │   └── diagram.py          # Mermaid diagram generator
│   └── api/
│       └── routes.py           # HTTP routes
└── rachna-frontend/            # Vite + React frontend
    ├── src/
    │   ├── App.tsx
    │   ├── components/
    │   │   ├── Chat.tsx
    │   │   └── OutputPanel.tsx
    │   ├── hooks/
    │   │   └── useChat.ts
    │   └── lib/
    │       └── api.ts
    └── package.json
```

---

## Team

Built by the **Vihayas Cloud** team at Google I/O Hackathon 2026.
