from __future__ import annotations

import os
from typing import Any, Optional

import httpx

SADHAK_BASE = os.getenv("SADHAK_API_URL", "http://localhost:8080")
TIMEOUT = 10.0


async def search_vms(
    provider: str,
    region: str,
    vcpus_min: Optional[int] = None,
    vcpus_max: Optional[int] = None,
    memory_gb_min: Optional[float] = None,
    optimization: Optional[str] = None,
    current_gen: bool = True,
    page_size: int = 5,
) -> list[dict[str, Any]]:
    params: dict[str, Any] = {
        "provider": provider,
        "region": region,
        "current_gen": str(current_gen).lower(),
        "page_size": page_size,
    }
    if vcpus_min is not None:
        params["vcpus_min"] = vcpus_min
    if vcpus_max is not None:
        params["vcpus_max"] = vcpus_max
    if memory_gb_min is not None:
        params["memory_gb_min"] = memory_gb_min
    if optimization:
        params["optimization"] = optimization

    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        resp = await client.get(f"{SADHAK_BASE}/api/v1/vms", params=params)
        resp.raise_for_status()
        return resp.json().get("data", [])


async def get_vm_pricing(instance_name: str, region: str) -> list[dict[str, Any]]:
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        resp = await client.get(
            f"{SADHAK_BASE}/api/v1/vms/{instance_name}/pricing",
            params={"region": region},
        )
        resp.raise_for_status()
        return resp.json().get("pricing", [])


async def get_regions(provider: str) -> list[dict[str, Any]]:
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        resp = await client.get(
            f"{SADHAK_BASE}/api/v1/regions",
            params={"provider": provider},
        )
        resp.raise_for_status()
        return resp.json().get("regions", [])


async def get_on_demand_price(instance_name: str, region: str) -> Optional[float]:
    """Return hourly on-demand price for an instance, or None if unavailable."""
    rows = await get_vm_pricing(instance_name, region)
    for row in rows:
        if row.get("pricing_model") == "on_demand" and row.get("pricing_term") == "on_demand":
            price = row.get("price_per_hour")
            if price is not None:
                return float(price)
    # Fallback: any on_demand row
    for row in rows:
        if row.get("pricing_model") == "on_demand":
            price = row.get("price_per_hour")
            if price is not None:
                return float(price)
    return None
