from __future__ import annotations

from collections import defaultdict
from typing import Any


def generate_mermaid(cluster_json: dict) -> str:
    resources: list[dict[str, Any]] = cluster_json.get("resources", [])

    # Index resources by name and type
    by_type: dict[str, list[dict]] = defaultdict(list)
    by_name: dict[str, dict] = {}
    for r in resources:
        by_type[r.get("type", "")].append(r)
        if r.get("name"):
            by_name[r["name"]] = r

    lines: list[str] = ["graph TD"]
    edges: list[str] = []

    # Build safe node IDs (strip hyphens/spaces for Mermaid)
    def node_id(name: str) -> str:
        return name.upper().replace("-", "_").replace(" ", "_")

    # Determine VPC and subnet groupings
    vpcs = by_type.get("vpc", [])
    subnets = by_type.get("subnet", [])

    # Group subnets by AZ
    az_subnets: dict[str, list[dict]] = defaultdict(list)
    for sn in subnets:
        az = sn.get("availability_zone", "")
        az_subnets[az].append(sn)

    # Resources that live inside a VPC subgraph
    inside_vpc: set[str] = set()

    def label_node(r: dict) -> str:
        rtype = r.get("type", "")
        name = r.get("name", "")
        if rtype == "kubernetes_cluster":
            pools = r.get("node_pools", [])
            if pools:
                p = pools[0]
                inst = p.get("instance_type") or f"{p.get('machine_size', {}).get('cpu', '?')}vCPU"
                nodes = p.get("min_nodes", "?")
                return f"{name}<br/>{inst} x{nodes}"
            return name
        if rtype == "virtual_machine":
            inst = r.get("instance_type") or ""
            ms = r.get("machine_size") or {}
            size = inst or f"{ms.get('cpu', '?')}vCPU {ms.get('memory_gb', '?')}GB"
            return f"{name}<br/>{size}"
        if rtype == "relational_db":
            engine = r.get("engine", "")
            ver = r.get("version", "")
            cls = r.get("instance_class", "")
            return f"{name}<br/>{engine} {ver}<br/>{cls}"
        if rtype == "cache_storage":
            engine = r.get("engine", "")
            ver = r.get("version", "")
            node = r.get("node_type", "")
            return f"{name}<br/>{engine} {ver}<br/>{node}"
        if rtype == "load_balancer":
            scheme = r.get("scheme", "")
            return f"{name}<br/>{scheme}"
        if rtype == "subnet":
            cidr = r.get("cidr_block", "")
            pub = "public" if r.get("public") else "private"
            return f"{name}<br/>{cidr} - {pub}"
        return name

    def node_shape(r: dict, lbl: str) -> str:
        rtype = r.get("type", "")
        nid = node_id(r["name"])
        if rtype == "load_balancer":
            return f'{nid}["{lbl}"]'
        return f'{nid}["{lbl}"]'

    indent = "  "

    # Emit load balancers outside VPC (public-facing)
    for r in by_type.get("load_balancer", []):
        lbl = label_node(r)
        lines.append(f"{indent}{node_shape(r, lbl)}")
        inside_vpc.add(r["name"])  # we'll handle LB positioning manually

    # Emit VPC subgraphs
    if vpcs:
        for vpc in vpcs:
            vpc_name = vpc["name"]
            cidr = vpc.get("cidr_block", "")
            lines.append(f'{indent}subgraph {node_id(vpc_name)}["{vpc_name} {cidr}"]')

            # Group subnets by AZ inside this VPC
            vpc_subnets = [
                sn for sn in subnets
                if (sn.get("vpc_ref") or {}).get("name") == vpc_name
            ]
            az_groups: dict[str, list[dict]] = defaultdict(list)
            loose_subnets: list[dict] = []
            for sn in vpc_subnets:
                az = sn.get("availability_zone", "")
                if az:
                    az_groups[az].append(sn)
                else:
                    loose_subnets.append(sn)

            for az, az_sn_list in az_groups.items():
                lines.append(f'{indent * 2}subgraph {node_id(az)}["{az}"]')
                for sn in az_sn_list:
                    lbl = label_node(sn)
                    lines.append(f'{indent * 3}{node_shape(sn, lbl)}')
                    inside_vpc.add(sn["name"])
                lines.append(f'{indent * 2}end')

            for sn in loose_subnets:
                lbl = label_node(sn)
                lines.append(f'{indent * 2}{node_shape(sn, lbl)}')
                inside_vpc.add(sn["name"])

            # Emit other resources that reference this VPC
            for rtype_key in ("kubernetes_cluster", "virtual_machine", "container_instance",
                              "relational_db", "cache_storage", "firewall"):
                for r in by_type.get(rtype_key, []):
                    vpc_ref = (r.get("network_ref") or {}).get("name") or ""
                    refs = [x.get("name") for x in r.get("network_refs", [])]
                    subnet_refs = [x.get("name") for x in r.get("subnet_refs", [])]
                    # Belongs to this VPC if it references it directly or references one of its subnets
                    related = (
                        vpc_ref == vpc_name
                        or vpc_name in refs
                        or any(
                            by_name.get(sref, {}).get("vpc_ref", {}).get("name") == vpc_name
                            for sref in (refs + subnet_refs)
                        )
                    )
                    if related and r["name"] not in inside_vpc:
                        lbl = label_node(r)
                        lines.append(f'{indent * 2}{node_shape(r, lbl)}')
                        inside_vpc.add(r["name"])

            lines.append(f"{indent}end")
    else:
        # No VPC — emit compute/data resources at top level
        for rtype_key in ("kubernetes_cluster", "virtual_machine", "container_instance",
                          "relational_db", "cache_storage"):
            for r in by_type.get(rtype_key, []):
                if r["name"] not in inside_vpc:
                    lbl = label_node(r)
                    lines.append(f"{indent}{node_shape(r, lbl)}")
                    inside_vpc.add(r["name"])

    # Any remaining resources not yet emitted
    for r in resources:
        if r.get("name") and r["name"] not in inside_vpc and r.get("type") not in ("vpc", "subnet", "load_balancer"):
            lbl = label_node(r)
            lines.append(f"{indent}{node_shape(r, lbl)}")

    # ---------------------------------------------------------------------------
    # Edges
    # ---------------------------------------------------------------------------

    # LB → k8s / VM
    for lb in by_type.get("load_balancer", []):
        lb_id = node_id(lb["name"])
        for rtype_key in ("kubernetes_cluster", "virtual_machine"):
            for r in by_type.get(rtype_key, []):
                edges.append(f"{indent}{lb_id} --> {node_id(r['name'])}")

    # k8s / VM → DB
    compute = by_type.get("kubernetes_cluster", []) + by_type.get("virtual_machine", [])
    for c in compute:
        cid = node_id(c["name"])
        for db in by_type.get("relational_db", []):
            edges.append(f"{indent}{cid} --> {node_id(db['name'])}")
        for cache in by_type.get("cache_storage", []):
            edges.append(f"{indent}{cid} --> {node_id(cache['name'])}")

    lines.extend(edges)

    return "\n".join(lines)
