from __future__ import annotations

import json
from typing import Any

from tools import sadhak_client
from tools.cost_estimator import estimate, compare_providers
from schema.cluster import validate_cluster
from schema.diagram import generate_mermaid


async def handle_search_vm_instances(args: dict[str, Any]) -> dict:
    results = await sadhak_client.search_vms(
        provider=args["provider"],
        region=args["region"],
        vcpus_min=args.get("vcpus_min"),
        vcpus_max=args.get("vcpus_max"),
        memory_gb_min=args.get("memory_gb_min"),
        optimization=args.get("optimization"),
        current_gen=args.get("current_gen", True),
        page_size=args.get("page_size", 5),
    )
    return {"instances": results, "count": len(results)}


async def handle_get_vm_pricing(args: dict[str, Any]) -> dict:
    rows = await sadhak_client.get_vm_pricing(
        instance_name=args["instance_name"],
        region=args["region"],
    )
    on_demand = [
        r for r in rows
        if r.get("pricing_model") == "on_demand"
    ]
    return {"pricing": on_demand or rows}


async def handle_get_supported_regions(args: dict[str, Any]) -> dict:
    regions = await sadhak_client.get_regions(provider=args["provider"])
    return {"regions": regions}


async def handle_submit_cluster_json(args: dict[str, Any]) -> dict:
    cluster = args["cluster"]
    valid, errors = validate_cluster(cluster)
    if valid:
        diagram = generate_mermaid(cluster)
        return {"valid": True, "errors": [], "cluster": cluster, "diagram": diagram}
    return {"valid": False, "errors": errors, "cluster": cluster, "diagram": ""}


async def handle_estimate_costs(args: dict[str, Any]) -> dict:
    return await estimate(args["cluster"])


async def handle_compare_provider_costs(args: dict[str, Any]) -> dict:
    return await compare_providers(args["cluster"])


HANDLERS: dict[str, Any] = {
    "search_vm_instances": handle_search_vm_instances,
    "get_vm_pricing": handle_get_vm_pricing,
    "get_supported_regions": handle_get_supported_regions,
    "submit_cluster_json": handle_submit_cluster_json,
    "estimate_costs": handle_estimate_costs,
    "compare_provider_costs": handle_compare_provider_costs,
}


async def dispatch(tool_name: str, args_json: str) -> Any:
    handler = HANDLERS.get(tool_name)
    if handler is None:
        return {"error": f"Unknown tool: {tool_name}"}
    try:
        args = json.loads(args_json) if isinstance(args_json, str) else args_json
        return await handler(args)
    except Exception as exc:
        return {"error": str(exc)}
