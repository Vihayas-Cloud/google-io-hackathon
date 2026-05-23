# Rachna Agent — CLAUDE.md

## What this is

Rachna is an AI infrastructure design agent for the Vihayas platform. The user describes what they need in plain English; the agent asks clarifying questions, then generates a valid `cluster.json` (Vihayas IaC format) grounded in real cloud service data from the Sadhak API. It also produces a Mermaid architecture diagram and cross-provider cost comparison.

**The backend and frontend are fully built.** Do not add features beyond what is described here.

---

## Repository layout

```
rachna-agent/              ← Python backend
  main.py                  ← FastAPI app entry point, port 8000
  requirements.txt
  .env / .env.example
  api/
    routes.py              ← POST /chat, GET /session/{id}, DELETE /session/{id}
  agent/
    loop.py                ← LiteLLM tool-use loop, session management, error handling
    prompts.py             ← SYSTEM_PROMPT (drives 3-phase behaviour + schema reference)
  tools/
    definitions.py         ← OpenAI-format tool schemas (5 tools, consumed by LiteLLM)
    handlers.py            ← tool name → handler function dispatch
    sadhak_client.py       ← async httpx client for Sadhak API
    cost_estimator.py      ← VM costs (real via Sadhak) + estimates for DB/cache/LB
  schema/
    cluster.py             ← Pydantic models mirroring vihayas-schema Go structs exactly
    diagram.py             ← generate_mermaid(cluster_json) -> str
  tests/

rachna-frontend/           ← Vite + React + TypeScript frontend (fully built)
  src/
    App.tsx                ← split-pane layout (chat left, output right)
    components/
      Chat.tsx             ← message thread, tool call pills, input
      OutputPanel.tsx      ← JSON tab + Diagram tab + Compare tab + cost card
    hooks/
      useChat.ts           ← streaming event consumer, session state
    lib/
      api.ts               ← streamChat(), deleteSession(), TypeScript event types

../vihayas-schema/         ← Go struct definitions — authoritative schema source
../sadhak-api/             ← Running Go API — live catalog and pricing data
```

---

## Tech stack

| Concern | Choice |
|---|---|
| LLM | LiteLLM — model set via `LLM_MODEL` env var |
| API | FastAPI + uvicorn |
| HTTP client | httpx (async) |
| Validation | Pydantic v2 |
| Frontend | Vite + React + TypeScript + `@vihayas-cloud/ui` component library |
| Diagram | Mermaid (rendered in browser — no React Flow) |
| JSON display | `<pre>` with `JSON.stringify` |

---

## LLM configuration

All LLM calls go through LiteLLM. **Never import Anthropic or OpenAI SDK directly.**

```python
MODEL = os.getenv("LLM_MODEL", "claude-sonnet-4-6")
response = await litellm.acompletion(model=MODEL, messages=messages, tools=TOOL_DEFINITIONS)
```

Current `.env`:
```
LLM_MODEL=gemini/gemini-3.1-flash-lite
GEMINI_API_KEY=...
SADHAK_API_URL=http://localhost:8080
```

**Model reliability note:** `gemini-3.1-flash-lite` can get stuck in tool loops on complex flows. `gemini/gemini-3-flash-preview` is more reliable. The agent loop has guards against this (see below).

Swap model by changing `LLM_MODEL` in `.env` and restarting uvicorn (hot-reload does NOT pick up `.env` changes).

---

## Agent behaviour — three phases

The system prompt in `agent/prompts.py` drives all three phases. No explicit state machine.

### Phase 1: DISCOVERY
Collects 8 required fields conversationally before calling any tools:
1. Cloud provider (`aws` | `gcp` | `azure`)
2. Target region
3. Primary workload type
4. Scale (DAU / RPS / data volume)
5. Database engine + HA requirements
6. Caching / messaging needs
7. Availability posture (best-effort vs multi-AZ)
8. Budget posture (cost-optimised vs performance)

### Phase 2: GENERATION
Tool call sequence (enforced by system prompt):
1. `get_supported_regions` — validate region code
2. `search_vm_instances` — get real instance types (never invent names)
3. Build cluster.json following the schema exactly
4. `submit_cluster_json` — validate + generate diagram; self-correct on errors
5. `compare_provider_costs` — runs costs for all 3 providers at once

### Phase 3: REFINEMENT
Accepts follow-ups ("add read replica", "switch to GCP") and re-calls only the affected tools.

---

## Tools (5)

All definitions in `tools/definitions.py`, all handlers in `tools/handlers.py`.

### 1. `search_vm_instances`
**Calls:** `GET /api/v1/vms?provider=&region=&vcpus_min=&...`
**Returns:** top N VM overviews with `instance_name`, vCPUs, memory, `on_demand_price`

### 2. `get_vm_pricing`
**Calls:** `GET /api/v1/vms/{instance_name}/pricing?region=`
**Returns:** pricing rows — filter for `pricing_model="on_demand"`

### 3. `get_supported_regions`
**Calls:** `GET /api/v1/regions?provider=`
**Returns:** list of `{region_code, region_name}`

### 4. `submit_cluster_json`
Validates cluster against Pydantic schema, generates Mermaid diagram.
**Returns:** `{valid: bool, errors: list[str], cluster: dict, diagram: str}`
Agent must self-correct and retry if `valid` is false.

### 5. `compare_provider_costs`
Runs cost estimates for **all three providers** (AWS, GCP, Azure) for the same workload.
For the chosen provider: uses real Sadhak VM pricing.
For other providers: finds equivalent instances by vCPU/memory via `search_vms`, fetches real pricing.
DB / cache / LB: rough estimates (labelled).

**Do not add `estimate_costs` back as a separate tool.** The loop derives the `cost_estimate` event (chosen provider) from the comparison result automatically.

**Returns:**
```json
{
  "providers": [
    {"provider": "aws", "region": "us-east-1", "total_monthly_usd": 312.40, "breakdown": [...]},
    {"provider": "gcp", "region": "us-east1",  "total_monthly_usd": 298.00, "breakdown": [...]},
    {"provider": "azure","region": "eastus",   "total_monthly_usd": 330.00, "breakdown": [...]}
  ],
  "note": "VM costs from live Sadhak pricing. DB, cache, LB are estimates."
}
```

---

## Streaming events (POST /chat)

```
{"type": "text",            "delta": "..."}
{"type": "tool_call",       "name": "...", "args": {...}}
{"type": "tool_result",     "name": "...", "result": {...}}
{"type": "cluster_json",    "data": {...}}
{"type": "diagram",         "data": "graph TD ..."}
{"type": "cost_estimate",   "data": {"provider": "aws", "region": "us-east-1", "total_monthly_usd": 312.40, "breakdown": [...]}}
{"type": "cost_comparison", "data": {"providers": [...], "note": "..."}}
{"type": "error",           "message": "Rate limit reached — please wait a moment."}
{"type": "done"}
```

`cost_estimate` is the chosen provider's slice from `cost_comparison`, emitted automatically by the loop — the frontend cost card shows provider icon + region in its header.

---

## Agent loop guards (`agent/loop.py`)

- **Max 20 iterations** per turn — yields error event and stops if exceeded
- **Max 3 consecutive identical tool calls** — detects spinning and stops with an error
- **Exception handler** — catches all LLM/tool exceptions, maps to friendly messages, pops the dangling user message from history so retry works cleanly
- **`api/routes.py`** has a second catch layer for anything that escapes the generator

---

## cluster.json schema

Defined in `schema/cluster.py`. **Must match `../vihayas-schema/` Go structs exactly.**
The authoritative type registry is `../vihayas-schema/resources/registry/registry.go`.

### Top-level structure
```json
{
  "name": "my-cluster",
  "description": "...",
  "default_region": "us-east-1",
  "cloud_provider": "aws",
  "resources": [],
  "tags": {}
}
```

Resources are a **flat array** — never nest as `subnets`, `compute`, `databases` etc.

### Resource type strings (from registry.go)

| Category | type string |
|---|---|
| Compute | `virtual_machine`, `kubernetes_cluster`, `container_instance`, `function_runtime` |
| Database | `relational_db`, `nosql_db`, `document_db`, `cache_storage` |
| Network | `vpc`, `subnet`, `firewall`, `load_balancer`, `public_ip`, `dns_zone` |
| Storage | `object_storage`, `file_storage` |
| Security | `secret`, `iam_role` |

**Critical:** cache type is `"cache_storage"` — NOT `"cache_storage_db"`.

### Base fields (every resource)
```json
{"name": "...", "uuid": "<uuid4>", "type": "...", "region": "...", "description": "", "tags": {}}
```

### Cross-resource references
```json
{"name": "main-vpc", "type": "vpc"}
```

### Key resource schemas

**vpc**
```json
{"type": "vpc", "cidr_block": "10.0.0.0/16", "enable_dns": true, "enable_dns_hostnames": true, "flow_logs": false}
```

**subnet**
```json
{"type": "subnet", "cidr_block": "10.0.1.0/24", "availability_zone": "us-east-1a",
 "public": true, "map_public_ip_on_launch": false, "vpc_ref": {"name": "main-vpc", "type": "vpc"}}
```

**kubernetes_cluster**
```json
{"type": "kubernetes_cluster", "version": "1.29",
 "node_pools": [{"name": "default", "machine_size": {"cpu": 2, "memory_gb": 4},
                  "instance_type": "t3.medium", "auto_scale": true, "min_nodes": 2, "max_nodes": 6,
                  "disk_size_gb": 50, "disk_type": "ssd"}],
 "network_ref": {"name": "main-vpc", "type": "vpc"},
 "subnet_refs": [{"name": "private-subnet-1", "type": "subnet"}],
 "master_auth": {"rbac": true, "client_certificate": false},
 "networking": {"network_policy": true},
 "high_availability": true, "logging_enabled": true, "monitoring_enabled": true}
```

**virtual_machine**
```json
{"type": "virtual_machine", "machine_size": {"cpu": 2, "memory_gb": 4},
 "instance_type": "t3.medium", "image_id": "ubuntu-22.04", "billing_model": "on_demand",
 "storage": [{"type": "ssd", "size_gb": 20, "is_boot_disk": true}],
 "network_refs": [{"name": "public-subnet-1", "type": "subnet"}], "auto_restart": true}
```

**relational_db**
```json
{"type": "relational_db", "engine": "postgres", "version": "15", "instance_class": "db.t3.medium",
 "storage_gb": 100, "storage_type": "gp3", "storage_autoscale": true,
 "network_refs": [{"name": "private-subnet-1", "type": "subnet"}],
 "backup_retention_days": 7, "high_availability": true, "multi_az": true, "read_replicas": 1,
 "admin_user": "admin", "admin_password_ref": {"name": "db-secret", "type": "secret"},
 "encryption_enabled": true, "deletion_protection": true}
```

**cache_storage** ← type is `"cache_storage"`, not `"cache_storage_db"`
```json
{"type": "cache_storage", "engine": "redis", "version": "7.0", "node_type": "cache.t3.micro",
 "num_shards": 1, "replicas_per_shard": 1, "cluster_mode": false,
 "network_refs": [{"name": "private-subnet-1", "type": "subnet"}],
 "multi_az": false, "auto_failover": false, "transit_encryption": true,
 "at_rest_encryption": true, "snapshot_retention_days": 1, "auth_enabled": true}
```

**load_balancer** — uses `lb_type` (not `type`) for application/network/classic
```json
{"type": "load_balancer", "lb_type": "application", "scheme": "internet-facing",
 "subnet_refs": [{"name": "public-subnet-1", "type": "subnet"}],
 "ip_address_type": "ipv4", "cross_zone": true,
 "health_check": {"protocol": "HTTP", "port": 80, "path": "/health",
                   "interval_seconds": 30, "timeout_seconds": 5, "healthy_threshold": 2, "unhealthy_threshold": 3},
 "listeners": [{"protocol": "HTTPS", "port": 443,
                 "target_groups": [{"protocol": "HTTP", "port": 80, "target_type": "ip",
                                    "targets": [], "health_check": {"protocol": "HTTP", "port": 80,
                                    "path": "/health", "interval_seconds": 30, "timeout_seconds": 5,
                                    "healthy_threshold": 2, "unhealthy_threshold": 3}}]}]}
```

**firewall**
```json
{"type": "firewall", "vpc_ref": {"name": "main-vpc", "type": "vpc"},
 "ingress_rules": [{"protocol": "tcp", "from_port": 443, "to_port": 443, "cidr_blocks": ["0.0.0.0/0"]}],
 "egress_rules": [{"protocol": "-1", "from_port": 0, "to_port": 0, "cidr_blocks": ["0.0.0.0/0"]}]}
```

**secret** (used for password references)
```json
{"type": "secret"}
```

---

## Cost estimation logic

Real pricing via Sadhak for VMs only. Everything else is a labelled estimate.

```
virtual_machine / kubernetes_cluster node pool → GET /api/v1/vms/{instance}/pricing?region=
                                                  price_per_hour × 730 × nodes = monthly

relational_db   → tier from instance_class suffix: micro→$15, small→$30, medium→$60, large→$120
cache_storage   → tier from node_type suffix:       micro→$15, small→$30, medium→$60, large→$120
load_balancer   → flat $18/month
vpc/subnet/firewall → $0

Cross-provider: find nearest vCPU/memory match via search_vms, then fetch real pricing.
```

Always tag each line item: `"source": "real"` or `"source": "estimate"`.

---

## Mermaid diagram generation (`schema/diagram.py`)

- Uses `<br/>` for line breaks inside labels (not `\n` — Mermaid rejects it)
- All labels are double-quoted to avoid parse errors with special characters
- No bare parentheses in label text (use ` - public` not `(public)`)
- VPC → subgraph, AZs → nested subgraphs
- LB emitted outside VPC boundary (public-facing)
- Edges: LB → compute, compute → DB/cache

---

## FastAPI routes

### `POST /chat`
```json
Request:  {"session_id": "abc123", "message": "I need a SaaS backend on AWS"}
Response: StreamingResponse — newline-delimited JSON (see Streaming events above)
```

### `GET /session/{session_id}`
Returns: `{session_id, messages, cluster_json, diagram, cost_estimate, cost_comparison}`

### `DELETE /session/{session_id}`
Clears session. Used by the frontend "Start over" button.

Sessions are stored in an in-memory dict. No database needed.

---

## Frontend layout

```
┌───────────────────┬────────────────────────────────────────────────┐
│  Chat (40%)       │  Output panel (60%)                            │
│                   │  Tabs: [cluster.json] [Diagram] [Compare]      │
│  message thread   │                                                │
│  tool call pills  │  Cost card below tabs:                         │
│  input box        │  "Current Estimate · AWS logo · us-east-1"     │
│  Start over btn   │                                                │
└───────────────────┴────────────────────────────────────────────────┘
```

- Chat pane widens to 60% when input is focused (`onFocusChange`)
- `cost_estimate` event → cost card (shows provider icon + region in header)
- `cost_comparison` event → Compare tab (3 provider cards, cheapest highlighted)
- `error` event → shown as assistant message bubble
- `diagram` event → `mermaid.render()` → SVG in Diagram tab

---

## What NOT to build

- MCP server for vihayas-schema — schema is static; Pydantic models in `schema/cluster.py` are the source of truth for Rachna
- LangGraph — the `while True` loop in `agent/loop.py` is sufficient; add LangGraph only if explicit human-approval gates between phases are needed
- Persistent session storage — in-memory dict is fine for the demo
- Auth / API keys on Rachna itself
- React Flow diagram — Mermaid is faster and sufficient

---

## Running locally

```bash
# Backend
cd rachna-agent
source .venv/bin/activate
uvicorn main:app --reload --port 8000
# NOTE: .env changes require a full restart (Ctrl+C + re-run), not just file save

# Frontend
cd rachna-frontend
npm run dev    # port 5173, proxies /chat and /session to localhost:8000
```

Kill a stuck uvicorn: `lsof -ti :8000 | xargs kill -9`
