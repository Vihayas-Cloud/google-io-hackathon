from __future__ import annotations

from typing import Any, Optional

from tools.sadhak_client import get_on_demand_price, search_vms

HOURS_PER_MONTH = 730

_DB_ESTIMATES: dict[str, float] = {
    "micro": 15.0,
    "small": 30.0,
    "medium": 60.0,
    "large": 120.0,
    "xlarge": 240.0,
    "2xlarge": 480.0,
}

_CACHE_ESTIMATES: dict[str, float] = {
    "micro": 15.0,
    "small": 30.0,
    "medium": 60.0,
    "large": 120.0,
}

LB_MONTHLY = 18.0
OBJECT_STORAGE_BASE_MONTHLY = 2.0   # ~1 GB + low request volume baseline
FILE_STORAGE_PER_GB_MONTHLY = 0.12  # rough average across managed NFS services
DNS_ZONE_MONTHLY = 0.50             # Route53 / Cloud DNS / Azure DNS per zone
PUBLIC_IP_STATIC_MONTHLY = 4.0      # static/reserved IP across all providers
FUNCTION_RUNTIME_BASE_MONTHLY = 0.50  # serverless baseline at low invocation count
NOSQL_DB_MONTHLY = 5.0              # on-demand NoSQL baseline

# Geo-bucket → equivalent region per provider
_GEO_REGIONS: dict[str, dict[str, str]] = {
    "us-east":  {"aws": "us-east-1",      "gcp": "us-east1",        "azure": "eastus"},
    "us-west":  {"aws": "us-west-2",      "gcp": "us-west1",        "azure": "westus2"},
    "eu":       {"aws": "eu-west-1",      "gcp": "europe-west1",    "azure": "westeurope"},
    "ap":       {"aws": "ap-southeast-1", "gcp": "asia-southeast1", "azure": "southeastasia"},
}


def _tier_from_class(instance_class: str) -> str:
    parts = instance_class.split(".")
    return parts[-1] if parts else "medium"


def _detect_geo(region: str) -> str:
    r = region.lower()
    if any(x in r for x in ("west-2", "west-1", "us-west", "uswest", "westus")):
        return "us-west"
    if any(x in r for x in ("us-east", "us-central", "east-1", "eastus", "us-east1", "northamerica")):
        return "us-east"
    if any(x in r for x in ("eu", "europe", "westeurope", "northeurope")):
        return "eu"
    if any(x in r for x in ("ap", "asia", "pacific", "southeast", "northeast", "southasia")):
        return "ap"
    return "us-east"


def _equivalent_region(source_region: str, target_provider: str) -> str:
    geo = _detect_geo(source_region)
    return _GEO_REGIONS[geo][target_provider]


def _parse_cpu_cores(cpu_str: str) -> float:
    """Parse Kubernetes-style CPU string (e.g. '500m', '1', '2') to float cores."""
    try:
        s = str(cpu_str).strip()
        if s.endswith("m"):
            return float(s[:-1]) / 1000.0
        return float(s)
    except (ValueError, TypeError):
        return 0.5


def _parse_memory_gb(mem_str: str) -> float:
    """Parse Kubernetes-style memory string (e.g. '512Mi', '2Gi', '1G') to float GB."""
    try:
        s = str(mem_str).strip()
        if s.endswith("Gi"):
            return float(s[:-2])
        if s.endswith("Mi"):
            return float(s[:-2]) / 1024.0
        if s.endswith("G"):
            return float(s[:-1])
        if s.endswith("M"):
            return float(s[:-1]) / 1024.0
        return float(s) / (1024 ** 3)
    except (ValueError, TypeError):
        return 0.5


async def _find_equivalent_instance(
    provider: str,
    region: str,
    vcpus: int,
    memory_gb: float,
) -> tuple[Optional[str], Optional[float]]:
    """Find the closest matching instance on a provider and return (name, hourly_price)."""
    try:
        results = await search_vms(
            provider=provider,
            region=region,
            vcpus_min=vcpus,
            vcpus_max=vcpus * 2,
            memory_gb_min=memory_gb * 0.75,
            current_gen=True,
            page_size=5,
        )
        if not results:
            return None, None
        best = min(results, key=lambda r: abs(r.get("memory_mb", 0) / 1024 - memory_gb))
        instance_name = best.get("instance_name")
        if not instance_name:
            return None, None
        price = await get_on_demand_price(instance_name, region)
        return instance_name, price
    except Exception:
        return None, None


async def _breakdown_for_provider(
    provider: str,
    region: str,
    resources: list[dict],
) -> list[dict]:
    breakdown: list[dict] = []

    for res in resources:
        rtype = res.get("type", "")
        name = res.get("name", "unknown")

        if rtype == "virtual_machine":
            ms = res.get("machine_size") or {}
            vcpus = ms.get("cpu", 2)
            memory_gb = ms.get("memory_gb", 4.0)
            instance, price = await _find_equivalent_instance(provider, region, vcpus, memory_gb)
            monthly = round(price * HOURS_PER_MONTH, 2) if price else 30.0
            breakdown.append({
                "resource": name,
                "type": rtype,
                "instance": instance or "~equivalent",
                "monthly_usd": monthly,
                "source": "real" if price else "estimate",
            })

        elif rtype == "kubernetes_cluster":
            for pool in res.get("node_pools", []):
                pool_name = pool.get("name", "default")
                ms = pool.get("machine_size") or {}
                vcpus = ms.get("cpu", 2)
                memory_gb = ms.get("memory_gb", 4.0)
                min_nodes = pool.get("min_nodes", 1)
                instance, price = await _find_equivalent_instance(provider, region, vcpus, memory_gb)
                monthly = round(price * HOURS_PER_MONTH * min_nodes, 2) if price else round(30.0 * min_nodes, 2)
                breakdown.append({
                    "resource": f"{name} / {pool_name}",
                    "type": "kubernetes_node_pool",
                    "instance": instance or "~equivalent",
                    "nodes": min_nodes,
                    "monthly_usd": monthly,
                    "source": "real" if price else "estimate",
                })

        elif rtype == "container_instance":
            containers = res.get("containers", [])
            total_cpu = sum(
                _parse_cpu_cores(c.get("resources", {}).get("cpu_limit", "500m"))
                for c in containers
            ) or 0.5
            total_mem_gb = sum(
                _parse_memory_gb(c.get("resources", {}).get("memory_limit", "512Mi"))
                for c in containers
            ) or 0.5
            vcpus = max(1, round(total_cpu))
            instance, price = await _find_equivalent_instance(provider, region, vcpus, total_mem_gb)
            monthly = round(price * HOURS_PER_MONTH, 2) if price else round(max(10.0, total_cpu * 15.0), 2)
            breakdown.append({
                "resource": name,
                "type": rtype,
                "instance": instance or f"~{total_cpu:.1f}vCPU/{total_mem_gb:.1f}GB container",
                "monthly_usd": monthly,
                "source": "real" if price else "estimate",
            })

        elif rtype == "function_runtime":
            memory_mb = res.get("memory_mb", 256)
            max_instances = res.get("max_instances") or 1
            monthly = round(FUNCTION_RUNTIME_BASE_MONTHLY * max(1, max_instances / 10), 2)
            breakdown.append({
                "resource": name,
                "type": rtype,
                "instance": f"serverless {memory_mb}MB",
                "monthly_usd": monthly,
                "source": "estimate",
            })

        elif rtype == "relational_db":
            instance_class = res.get("instance_class", "db.t3.medium")
            tier = _tier_from_class(instance_class)
            monthly = _DB_ESTIMATES.get(tier, 60.0)
            read_replicas = res.get("read_replicas", 0)
            if read_replicas:
                monthly += monthly * read_replicas * 0.8
            breakdown.append({
                "resource": name,
                "type": rtype,
                "instance": f"~{tier} managed DB",
                "monthly_usd": round(monthly, 2),
                "source": "estimate",
            })

        elif rtype == "document_db":
            instance_class = res.get("instance_class") or "db.t3.medium"
            tier = _tier_from_class(instance_class)
            monthly = _DB_ESTIMATES.get(tier, 60.0)
            cluster_size = res.get("cluster_size", 1)
            if cluster_size > 1:
                monthly = monthly * cluster_size * 0.8
            breakdown.append({
                "resource": name,
                "type": rtype,
                "instance": f"~{tier} managed document DB ×{cluster_size}",
                "monthly_usd": round(monthly, 2),
                "source": "estimate",
            })

        elif rtype == "nosql_db":
            read_capacity = res.get("read_capacity") or 0
            write_capacity = res.get("write_capacity") or 0
            if read_capacity or write_capacity:
                monthly = round(
                    (read_capacity * 0.00013 + write_capacity * 0.00065) * HOURS_PER_MONTH, 2
                )
                monthly = max(NOSQL_DB_MONTHLY, monthly)
            else:
                monthly = NOSQL_DB_MONTHLY
            breakdown.append({
                "resource": name,
                "type": rtype,
                "instance": "managed NoSQL DB",
                "monthly_usd": monthly,
                "source": "estimate",
            })

        elif rtype == "cache_storage":
            node_type = res.get("node_type", "cache.t3.micro")
            tier = _tier_from_class(node_type)
            base = _CACHE_ESTIMATES.get(tier, 15.0)
            shards = res.get("num_shards", 1)
            replicas = res.get("replicas_per_shard", 1)
            breakdown.append({
                "resource": name,
                "type": rtype,
                "instance": f"~{tier} managed cache",
                "monthly_usd": round(base * shards * (1 + replicas), 2),
                "source": "estimate",
            })

        elif rtype == "object_storage":
            monthly = OBJECT_STORAGE_BASE_MONTHLY
            if res.get("replication_enabled"):
                monthly *= 1.5
            if res.get("versioning_enabled"):
                monthly *= 1.2
            breakdown.append({
                "resource": name,
                "type": rtype,
                "instance": "managed object storage",
                "monthly_usd": round(monthly, 2),
                "source": "estimate",
            })

        elif rtype == "file_storage":
            storage_gb = res.get("storage_gb", 20)
            monthly = max(5.0, round(storage_gb * FILE_STORAGE_PER_GB_MONTHLY, 2))
            breakdown.append({
                "resource": name,
                "type": rtype,
                "instance": f"managed file storage {storage_gb}GB",
                "monthly_usd": monthly,
                "source": "estimate",
            })

        elif rtype == "load_balancer":
            breakdown.append({
                "resource": name,
                "type": rtype,
                "monthly_usd": LB_MONTHLY,
                "source": "estimate",
            })

        elif rtype == "dns_zone":
            breakdown.append({
                "resource": name,
                "type": rtype,
                "monthly_usd": DNS_ZONE_MONTHLY,
                "source": "estimate",
            })

        elif rtype == "public_ip":
            if res.get("allocation_method", "static") == "static":
                breakdown.append({
                    "resource": name,
                    "type": rtype,
                    "monthly_usd": PUBLIC_IP_STATIC_MONTHLY,
                    "source": "estimate",
                })

        # vpc, subnet, firewall, secret, iam_role → $0, omit from breakdown

    return breakdown


async def estimate(cluster_json: dict) -> dict[str, Any]:
    resources: list[dict] = cluster_json.get("resources", [])
    default_region: str = cluster_json.get("default_region", "us-east-1")
    breakdown: list[dict] = []

    for res in resources:
        rtype = res.get("type", "")
        name = res.get("name", "unknown")
        region = res.get("region") or default_region

        if rtype == "virtual_machine":
            instance_type = res.get("instance_type")
            monthly = None
            source = "estimate"
            if instance_type:
                try:
                    price = await get_on_demand_price(instance_type, region)
                    if price is not None:
                        monthly = round(price * HOURS_PER_MONTH, 2)
                        source = "real"
                except Exception:
                    pass
            if monthly is None:
                monthly = 30.0
            breakdown.append({
                "resource": name,
                "type": rtype,
                "instance": instance_type or "unknown",
                "monthly_usd": monthly,
                "source": source,
            })

        elif rtype == "kubernetes_cluster":
            for pool in res.get("node_pools", []):
                pool_name = pool.get("name", "default")
                instance_type = pool.get("instance_type")
                min_nodes = pool.get("min_nodes", 1)
                monthly = None
                source = "estimate"
                if instance_type:
                    try:
                        price = await get_on_demand_price(instance_type, region)
                        if price is not None:
                            monthly = round(price * HOURS_PER_MONTH * min_nodes, 2)
                            source = "real"
                    except Exception:
                        pass
                if monthly is None:
                    monthly = round(30.0 * min_nodes, 2)
                breakdown.append({
                    "resource": f"{name} / {pool_name}",
                    "type": "kubernetes_node_pool",
                    "instance": instance_type or "unknown",
                    "nodes": min_nodes,
                    "monthly_usd": monthly,
                    "source": source,
                })

        elif rtype == "container_instance":
            containers = res.get("containers", [])
            total_cpu = sum(
                _parse_cpu_cores(c.get("resources", {}).get("cpu_limit", "500m"))
                for c in containers
            ) or 0.5
            total_mem_gb = sum(
                _parse_memory_gb(c.get("resources", {}).get("memory_limit", "512Mi"))
                for c in containers
            ) or 0.5
            monthly = round(max(10.0, total_cpu * 15.0), 2)
            breakdown.append({
                "resource": name,
                "type": rtype,
                "instance": f"~{total_cpu:.1f}vCPU/{total_mem_gb:.1f}GB container",
                "monthly_usd": monthly,
                "source": "estimate",
            })

        elif rtype == "function_runtime":
            memory_mb = res.get("memory_mb", 256)
            max_instances = res.get("max_instances") or 1
            monthly = round(FUNCTION_RUNTIME_BASE_MONTHLY * max(1, max_instances / 10), 2)
            breakdown.append({
                "resource": name,
                "type": rtype,
                "instance": f"serverless {memory_mb}MB",
                "monthly_usd": monthly,
                "source": "estimate",
            })

        elif rtype == "relational_db":
            instance_class = res.get("instance_class", "db.t3.medium")
            tier = _tier_from_class(instance_class)
            monthly = _DB_ESTIMATES.get(tier, 60.0)
            read_replicas = res.get("read_replicas", 0)
            if read_replicas:
                monthly += monthly * read_replicas * 0.8
            breakdown.append({
                "resource": name,
                "type": rtype,
                "instance": instance_class,
                "monthly_usd": round(monthly, 2),
                "source": "estimate",
            })

        elif rtype == "document_db":
            instance_class = res.get("instance_class") or "db.t3.medium"
            tier = _tier_from_class(instance_class)
            monthly = _DB_ESTIMATES.get(tier, 60.0)
            cluster_size = res.get("cluster_size", 1)
            if cluster_size > 1:
                monthly = monthly * cluster_size * 0.8
            breakdown.append({
                "resource": name,
                "type": rtype,
                "instance": f"{instance_class} ×{cluster_size}",
                "monthly_usd": round(monthly, 2),
                "source": "estimate",
            })

        elif rtype == "nosql_db":
            read_capacity = res.get("read_capacity") or 0
            write_capacity = res.get("write_capacity") or 0
            if read_capacity or write_capacity:
                monthly = round(
                    (read_capacity * 0.00013 + write_capacity * 0.00065) * HOURS_PER_MONTH, 2
                )
                monthly = max(NOSQL_DB_MONTHLY, monthly)
            else:
                monthly = NOSQL_DB_MONTHLY
            breakdown.append({
                "resource": name,
                "type": rtype,
                "instance": "managed NoSQL DB",
                "monthly_usd": monthly,
                "source": "estimate",
            })

        elif rtype == "cache_storage":
            node_type = res.get("node_type", "cache.t3.micro")
            tier = _tier_from_class(node_type)
            base = _CACHE_ESTIMATES.get(tier, 15.0)
            shards = res.get("num_shards", 1)
            replicas = res.get("replicas_per_shard", 1)
            breakdown.append({
                "resource": name,
                "type": rtype,
                "instance": node_type,
                "monthly_usd": round(base * shards * (1 + replicas), 2),
                "source": "estimate",
            })

        elif rtype == "object_storage":
            monthly = OBJECT_STORAGE_BASE_MONTHLY
            if res.get("replication_enabled"):
                monthly *= 1.5
            if res.get("versioning_enabled"):
                monthly *= 1.2
            breakdown.append({
                "resource": name,
                "type": rtype,
                "instance": "managed object storage",
                "monthly_usd": round(monthly, 2),
                "source": "estimate",
            })

        elif rtype == "file_storage":
            storage_gb = res.get("storage_gb", 20)
            monthly = max(5.0, round(storage_gb * FILE_STORAGE_PER_GB_MONTHLY, 2))
            breakdown.append({
                "resource": name,
                "type": rtype,
                "instance": f"managed file storage {storage_gb}GB",
                "monthly_usd": monthly,
                "source": "estimate",
            })

        elif rtype == "load_balancer":
            breakdown.append({
                "resource": name,
                "type": rtype,
                "monthly_usd": LB_MONTHLY,
                "source": "estimate",
            })

        elif rtype == "dns_zone":
            breakdown.append({
                "resource": name,
                "type": rtype,
                "monthly_usd": DNS_ZONE_MONTHLY,
                "source": "estimate",
            })

        elif rtype == "public_ip":
            if res.get("allocation_method", "static") == "static":
                breakdown.append({
                    "resource": name,
                    "type": rtype,
                    "monthly_usd": PUBLIC_IP_STATIC_MONTHLY,
                    "source": "estimate",
                })

        # vpc, subnet, firewall, secret, iam_role → $0, omit from breakdown

    total = round(sum(item["monthly_usd"] for item in breakdown), 2)
    return {
        "total_monthly_usd": total,
        "note": "VM costs sourced from live Sadhak pricing. All other costs are estimates.",
        "breakdown": breakdown,
    }


async def compare_providers(cluster_json: dict) -> dict[str, Any]:
    """Estimate costs for all three providers using equivalent instance specs."""
    source_provider: str = cluster_json.get("cloud_provider", "aws")
    source_region: str = cluster_json.get("default_region", "us-east-1")
    resources: list[dict] = cluster_json.get("resources", [])

    provider_results = []
    for provider in ("aws", "gcp", "azure"):
        region = source_region if provider == source_provider else _equivalent_region(source_region, provider)
        breakdown = await _breakdown_for_provider(provider, region, resources)
        provider_results.append({
            "provider": provider,
            "region": region,
            "total_monthly_usd": round(sum(i["monthly_usd"] for i in breakdown), 2),
            "breakdown": breakdown,
        })

    return {
        "providers": provider_results,
        "note": (
            "VM costs use live Sadhak pricing matched by vCPU/memory. "
            "All other costs are estimates. "
            "Cross-provider instances are nearest equivalents, not exact."
        ),
    }
