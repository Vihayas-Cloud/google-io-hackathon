TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "search_vm_instances",
            "description": (
                "Search for real VM instances from the Sadhak catalog matching the given criteria. "
                "Call this before naming any instance type in the cluster configuration."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "provider": {
                        "type": "string",
                        "enum": ["aws", "gcp", "azure"],
                        "description": "Cloud provider",
                    },
                    "region": {
                        "type": "string",
                        "description": "Normalized region code, e.g. us-east-1",
                    },
                    "vcpus_min": {"type": "integer", "description": "Minimum vCPUs"},
                    "vcpus_max": {"type": "integer", "description": "Maximum vCPUs"},
                    "memory_gb_min": {"type": "number", "description": "Minimum memory in GB"},
                    "optimization": {
                        "type": "string",
                        "enum": ["general_purpose", "compute_optimized", "memory_optimized", "storage_optimized"],
                        "description": "Instance optimization type",
                    },
                    "current_gen": {
                        "type": "boolean",
                        "description": "Only current generation instances (default true)",
                    },
                    "page_size": {
                        "type": "integer",
                        "description": "Number of results to return (default 5, keep small)",
                    },
                },
                "required": ["provider", "region"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_vm_pricing",
            "description": "Get real on-demand hourly pricing for a specific VM instance in a region.",
            "parameters": {
                "type": "object",
                "properties": {
                    "instance_name": {
                        "type": "string",
                        "description": "Instance type name, e.g. t3.medium",
                    },
                    "region": {
                        "type": "string",
                        "description": "Region code, e.g. us-east-1",
                    },
                },
                "required": ["instance_name", "region"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_supported_regions",
            "description": (
                "Get the list of valid region codes for a cloud provider. "
                "Always call this before choosing a region to avoid inventing invalid region names."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "provider": {
                        "type": "string",
                        "enum": ["aws", "gcp", "azure"],
                        "description": "Cloud provider",
                    },
                },
                "required": ["provider"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "submit_cluster_json",
            "description": (
                "Validate and submit the final cluster configuration. "
                "This generates the Mermaid architecture diagram. "
                "If validation fails, self-correct and call again. "
                "Do not return an invalid config to the user."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "cluster": {
                        "type": "object",
                        "description": "The full cluster.json object",
                    },
                },
                "required": ["cluster"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_provider_costs",
            "description": (
                "Estimate monthly costs across all three cloud providers (AWS, GCP, Azure) "
                "for the same workload. Always call this after submit_cluster_json succeeds — "
                "it returns the chosen provider's cost AND equivalent estimates for the other two, "
                "so there is no need to call estimate_costs separately."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "cluster": {
                        "type": "object",
                        "description": "The full cluster.json object",
                    },
                },
                "required": ["cluster"],
            },
        },
    },
]
