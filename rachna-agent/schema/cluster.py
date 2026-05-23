from __future__ import annotations

import uuid as _uuid
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Shared primitives (mirroring resources/base_resource.go)
# ---------------------------------------------------------------------------

class ResourceReference(BaseModel):
    name: str
    uuid: Optional[str] = None
    type: str
    cluster_name: Optional[str] = None


class Resource(BaseModel):
    name: str
    uuid: str = Field(default_factory=lambda: str(_uuid.uuid4()))
    region: Optional[str] = None
    tags: dict[str, str] = Field(default_factory=dict)
    description: str = ""


# ---------------------------------------------------------------------------
# Compute — virtual_machine_resource.go
# ---------------------------------------------------------------------------

class MachineSize(BaseModel):
    cpu: int
    memory_gb: int


class VMStorage(BaseModel):
    name: Optional[str] = None
    type: str = "ssd"          # "ssd" | "hdd" | "nvme"
    size_gb: int = 20
    iops: Optional[int] = None
    encrypted: bool = False
    is_boot_disk: bool = False


class GPU(BaseModel):
    type: str
    count: int = 1


class VirtualMachineResource(Resource):
    type: Literal["virtual_machine"] = "virtual_machine"
    machine_size: MachineSize
    instance_type: Optional[str] = None
    optimization: Optional[str] = None   # general_purpose | compute_optimized | memory_optimized | storage_optimized | accelerator_optimized
    image_id: str = "ubuntu-22.04"
    storage: list[VMStorage] = Field(default_factory=list)
    gpus: list[GPU] = Field(default_factory=list)
    billing_model: Optional[str] = None  # on_demand | spot | reserved
    ssh_keys: list[str] = Field(default_factory=list)
    network_refs: list[ResourceReference] = Field(default_factory=list)
    startup_script: Optional[str] = None
    auto_restart: bool = True
    availability_zone: Optional[str] = None


# ---------------------------------------------------------------------------
# Compute — kubernetes_cluster_resource.go
# ---------------------------------------------------------------------------

class NodeTaint(BaseModel):
    key: str
    value: str
    effect: str   # NoSchedule | PreferNoSchedule | NoExecute


class KubernetesNodePool(BaseModel):
    name: str
    machine_size: MachineSize
    instance_type: Optional[str] = None
    auto_scale: bool = True
    min_nodes: int = 2
    max_nodes: int = 6
    disk_size_gb: int = 50
    disk_type: Optional[str] = "ssd"
    node_labels: dict[str, str] = Field(default_factory=dict)
    node_taints: list[NodeTaint] = Field(default_factory=list)
    spot_instances: bool = False
    availability_zones: list[str] = Field(default_factory=list)


class KubernetesMasterAuth(BaseModel):
    username: Optional[str] = None
    password: Optional[str] = None
    client_certificate: bool = False
    rbac: bool = True


class KubernetesNetworking(BaseModel):
    service_cidr: Optional[str] = None
    pod_cidr: Optional[str] = None
    network_policy: bool = True


class KubernetesEncryption(BaseModel):
    secrets_encryption: bool = False
    encryption_key_ref: Optional[ResourceReference] = None


class KubernetesAddon(BaseModel):
    name: str
    version: Optional[str] = None
    config: dict[str, str] = Field(default_factory=dict)


class KubernetesClusterResource(Resource):
    type: Literal["kubernetes_cluster"] = "kubernetes_cluster"
    version: str = "1.29"
    node_pools: list[KubernetesNodePool] = Field(default_factory=list)
    network_ref: Optional[ResourceReference] = None
    subnet_refs: list[ResourceReference] = Field(default_factory=list)
    addons: list[KubernetesAddon] = Field(default_factory=list)
    api_access_list: list[str] = Field(default_factory=list)
    master_auth: KubernetesMasterAuth = Field(default_factory=KubernetesMasterAuth)
    networking: KubernetesNetworking = Field(default_factory=KubernetesNetworking)
    high_availability: bool = True
    encryption: Optional[KubernetesEncryption] = None
    logging_enabled: bool = True
    monitoring_enabled: bool = True


# ---------------------------------------------------------------------------
# Compute — container_instance_resource.go
# ---------------------------------------------------------------------------

class PortMapping(BaseModel):
    container_port: int
    host_port: Optional[int] = None
    protocol: str = "tcp"


class ContainerResources(BaseModel):
    cpu_limit: str = "500m"
    memory_limit: str = "512Mi"
    cpu_request: str = "250m"
    memory_request: str = "256Mi"


class VolumeMount(BaseModel):
    name: str
    mount_path: str
    read_only: bool = False


class ContainerVolume(BaseModel):
    name: str
    type: str = "empty_dir"
    host_path: Optional[str] = None
    storage_ref: Optional[ResourceReference] = None
    size_gb: Optional[int] = None


class ContainerSpec(BaseModel):
    name: str
    image: str
    command: list[str] = Field(default_factory=list)
    args: list[str] = Field(default_factory=list)
    environment: dict[str, str] = Field(default_factory=dict)
    port_mappings: list[PortMapping] = Field(default_factory=list)
    resources: ContainerResources = Field(default_factory=ContainerResources)
    volume_mounts: list[VolumeMount] = Field(default_factory=list)


class ContainerInstanceResource(Resource):
    type: Literal["container_instance"] = "container_instance"
    containers: list[ContainerSpec] = Field(default_factory=list)
    volumes: list[ContainerVolume] = Field(default_factory=list)
    network_refs: list[ResourceReference] = Field(default_factory=list)
    restart_policy: str = "Always"
    service_type: Optional[str] = None


# ---------------------------------------------------------------------------
# Compute — function_runtime_resource.go
# ---------------------------------------------------------------------------

class FunctionSource(BaseModel):
    type: str = "zip_archive"   # inline | zip_archive | repository | storage_ref
    content: Optional[str] = None
    source_url: Optional[str] = None
    source_branch: Optional[str] = None
    storage_ref: Optional[ResourceReference] = None
    zip_path: Optional[str] = None


class FunctionRuntimeResource(Resource):
    type: Literal["function_runtime"] = "function_runtime"
    runtime: str
    entry_point: str
    source: FunctionSource = Field(default_factory=FunctionSource)
    environment: dict[str, str] = Field(default_factory=dict)
    timeout_seconds: int = 60
    memory_mb: int = 256
    max_instances: Optional[int] = None
    min_instances: Optional[int] = None
    vpc_ref: Optional[ResourceReference] = None
    secret_refs: list[ResourceReference] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Database — relational_db_resources.go
# ---------------------------------------------------------------------------

class RelationalDBResource(Resource):
    type: Literal["relational_db"] = "relational_db"
    engine: str = "postgres"
    version: str = "15"
    instance_class: Optional[str] = None
    storage_gb: int = 100
    storage_type: Optional[str] = "gp3"
    storage_autoscale: bool = True
    max_storage_gb: Optional[int] = None
    network_refs: list[ResourceReference] = Field(default_factory=list)
    security_group_refs: list[ResourceReference] = Field(default_factory=list)
    backup_retention_days: int = 7
    backup_window: Optional[str] = None
    maintenance_window: Optional[str] = None
    high_availability: bool = True
    multi_az: bool = True
    read_replicas: int = 0
    admin_user: str = "admin"
    admin_password_ref: Optional[ResourceReference] = None
    parameters: dict[str, str] = Field(default_factory=dict)
    encryption_enabled: bool = True
    encryption_key_ref: Optional[ResourceReference] = None
    monitoring_enabled: bool = True
    performance_insights: bool = False
    deletion_protection: bool = True
    skip_final_snapshot: bool = False


# ---------------------------------------------------------------------------
# Database — cache_storage_db_resource.go  (type string: "cache_storage")
# ---------------------------------------------------------------------------

class CacheStorageResource(Resource):
    type: Literal["cache_storage"] = "cache_storage"
    engine: str = "redis"
    version: str = "7.0"
    node_type: str = "cache.t3.micro"
    num_shards: int = 1
    replicas_per_shard: int = 1
    cluster_mode: bool = False
    parameter_group: dict[str, str] = Field(default_factory=dict)
    network_refs: list[ResourceReference] = Field(default_factory=list)
    security_group_refs: list[ResourceReference] = Field(default_factory=list)
    multi_az: bool = False
    auto_failover: bool = False
    auto_minor_upgrade: bool = True
    maintenance_window: Optional[str] = None
    snapshot_retention_days: int = 1
    snapshot_window: Optional[str] = None
    auth_enabled: bool = True
    auth_token_ref: Optional[ResourceReference] = None
    transit_encryption: bool = True
    at_rest_encryption: bool = True
    encryption_key_ref: Optional[ResourceReference] = None
    monitoring_enabled: bool = True
    log_delivery_enabled: bool = False


# ---------------------------------------------------------------------------
# Database — document_db_resource.go
# ---------------------------------------------------------------------------

class DocumentDBResource(Resource):
    type: Literal["document_db"] = "document_db"
    engine: str = "mongodb"
    version: Optional[str] = None
    instance_class: Optional[str] = None
    cluster_size: int = 1
    storage_gb: int = 20
    backup_retention_days: int = 7
    network_refs: list[ResourceReference] = Field(default_factory=list)
    admin_user: str = "admin"
    admin_password_ref: Optional[ResourceReference] = None
    encryption_enabled: bool = True
    deletion_protection: bool = True


# ---------------------------------------------------------------------------
# Database — no_sql_db_resource.go
# ---------------------------------------------------------------------------

class NoSQLDBResource(Resource):
    type: Literal["nosql_db"] = "nosql_db"
    engine: str = "dynamodb"
    db_type: str = "key-value"
    throughput_mode: str = "on-demand"
    read_capacity: Optional[int] = None
    write_capacity: Optional[int] = None
    auto_scaling: bool = True
    encryption_enabled: bool = True
    backup_enabled: bool = True
    point_in_time_recovery: bool = True
    deletion_protection: bool = True
    monitoring_enabled: bool = True


# ---------------------------------------------------------------------------
# Network — VPC_resource.go
# ---------------------------------------------------------------------------

class VPCResource(Resource):
    type: Literal["vpc"] = "vpc"
    cidr_block: str = "10.0.0.0/16"
    enable_dns: bool = True
    enable_dns_hostnames: bool = True
    flow_logs: bool = False
    peering_refs: list[ResourceReference] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Network — subnet_resource.go
# ---------------------------------------------------------------------------

class SubnetResource(Resource):
    type: Literal["subnet"] = "subnet"
    vpc_ref: Optional[ResourceReference] = None
    cidr_block: str = "10.0.1.0/24"
    availability_zone: Optional[str] = None
    public: bool = False
    map_public_ip_on_launch: bool = False


# ---------------------------------------------------------------------------
# Network — firewall_resource.go
# ---------------------------------------------------------------------------

class FirewallRule(BaseModel):
    protocol: str = "tcp"
    from_port: int = 0
    to_port: int = 65535
    cidr_blocks: list[str] = Field(default_factory=list)
    source_groups: list[ResourceReference] = Field(default_factory=list)
    description: Optional[str] = None


class FirewallResource(Resource):
    type: Literal["firewall"] = "firewall"
    vpc_ref: Optional[ResourceReference] = None
    ingress_rules: list[FirewallRule] = Field(default_factory=list)
    egress_rules: list[FirewallRule] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Network — load_balancer_resource.go
#
# Note: The Go struct has a `Type` field that shadows Resource.Type in JSON.
# We use type="load_balancer" as the discriminator and lb_type for the LB kind.
# ---------------------------------------------------------------------------

class HealthCheckConfig(BaseModel):
    protocol: str = "HTTP"
    port: int = 80
    path: Optional[str] = "/health"
    interval_seconds: int = 30
    timeout_seconds: int = 5
    healthy_threshold: int = 2
    unhealthy_threshold: int = 3
    matcher: Optional[str] = None


class LoadBalancerTarget(BaseModel):
    resource_ref: Optional[ResourceReference] = None
    ip_address: Optional[str] = None
    port: Optional[int] = None
    weight: Optional[int] = None


class LoadBalancerTargetGroup(BaseModel):
    protocol: str = "HTTP"
    port: int = 80
    target_type: str = "ip"
    targets: list[LoadBalancerTarget] = Field(default_factory=list)
    health_check: HealthCheckConfig = Field(default_factory=HealthCheckConfig)


class LoadBalancerListener(BaseModel):
    protocol: str = "HTTPS"
    port: int = 443
    target_groups: list[LoadBalancerTargetGroup] = Field(default_factory=list)
    ssl_cert_ref: Optional[ResourceReference] = None


class LoadBalancerResource(Resource):
    type: Literal["load_balancer"] = "load_balancer"
    lb_type: str = "application"          # application | network | classic
    scheme: str = "internet-facing"        # internet-facing | internal
    subnet_refs: list[ResourceReference] = Field(default_factory=list)
    security_group_refs: list[ResourceReference] = Field(default_factory=list)
    listeners: list[LoadBalancerListener] = Field(default_factory=list)
    health_check: HealthCheckConfig = Field(default_factory=HealthCheckConfig)
    stickiness: bool = False
    cross_zone: bool = True
    ip_address_type: str = "ipv4"


# ---------------------------------------------------------------------------
# Network — public_ip_resource.go
# ---------------------------------------------------------------------------

class PublicIPResource(Resource):
    type: Literal["public_ip"] = "public_ip"
    domain: Optional[str] = None
    associated_with_ref: Optional[ResourceReference] = None
    allocation_method: str = "static"
    ip_version: str = "IPv4"


# ---------------------------------------------------------------------------
# Network — dns_zone_resource.go
# ---------------------------------------------------------------------------

class DNSZoneResource(Resource):
    type: Literal["dns_zone"] = "dns_zone"
    domain_name: str
    private: bool = False
    vpc_refs: list[ResourceReference] = Field(default_factory=list)
    dnssec_enabled: bool = False


# ---------------------------------------------------------------------------
# Storage — object_storage_resource.go
# ---------------------------------------------------------------------------

class ObjectStorageResource(Resource):
    type: Literal["object_storage"] = "object_storage"
    versioning_enabled: bool = False
    public_access: bool = False
    encryption_type: str = "managed"
    website_enabled: bool = False
    replication_enabled: bool = False


# ---------------------------------------------------------------------------
# Storage — file_storage_resource.go
# ---------------------------------------------------------------------------

class FileStorageResource(Resource):
    type: Literal["file_storage"] = "file_storage"
    storage_gb: int = 20
    protocol: str = "nfs"
    encrypted: bool = True
    network_refs: list[ResourceReference] = Field(default_factory=list)
    backup_enabled: bool = True
    auto_grow: bool = False


# ---------------------------------------------------------------------------
# Security (minimal stubs — enough for password/secret refs)
# ---------------------------------------------------------------------------

class SecretResource(Resource):
    type: Literal["secret"] = "secret"
    secret_type: Optional[str] = None


class IAMRoleResource(Resource):
    type: Literal["iam_role"] = "iam_role"
    assume_role_policy: Optional[str] = None


# ---------------------------------------------------------------------------
# Registry of known types
# ---------------------------------------------------------------------------

_TYPE_MAP: dict[str, type[Resource]] = {
    "virtual_machine": VirtualMachineResource,
    "kubernetes_cluster": KubernetesClusterResource,
    "container_instance": ContainerInstanceResource,
    "function_runtime": FunctionRuntimeResource,
    "relational_db": RelationalDBResource,
    "cache_storage": CacheStorageResource,
    "document_db": DocumentDBResource,
    "nosql_db": NoSQLDBResource,
    "vpc": VPCResource,
    "subnet": SubnetResource,
    "firewall": FirewallResource,
    "load_balancer": LoadBalancerResource,
    "public_ip": PublicIPResource,
    "dns_zone": DNSZoneResource,
    "object_storage": ObjectStorageResource,
    "file_storage": FileStorageResource,
    "secret": SecretResource,
    "iam_role": IAMRoleResource,
}


# ---------------------------------------------------------------------------
# Top-level Cluster (mirroring cluster/cluster.go)
# ---------------------------------------------------------------------------

class Cluster(BaseModel):
    name: str
    description: str = ""
    default_region: Optional[str] = None
    cloud_provider: Literal["aws", "gcp", "azure"]
    resources: list[dict[str, Any]] = Field(default_factory=list)
    tags: dict[str, str] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def validate_cluster(data: dict) -> tuple[bool, list[str]]:
    errors: list[str] = []

    try:
        cluster = Cluster.model_validate(data)
    except Exception as exc:
        return False, [str(exc)]

    seen_names: set[str] = set()
    for i, res in enumerate(cluster.resources):
        res_type = res.get("type")
        res_name = res.get("name", f"resource[{i}]")

        if not res_type:
            errors.append(f"{res_name}: missing 'type' field")
            continue

        if res_type not in _TYPE_MAP:
            errors.append(f"{res_name}: unknown resource type '{res_type}'")
            continue

        if res_name in seen_names:
            errors.append(f"duplicate resource name '{res_name}'")
        seen_names.add(res_name)

        try:
            _TYPE_MAP[res_type].model_validate(res)
        except Exception as exc:
            errors.append(f"{res_name} ({res_type}): {exc}")

    return len(errors) == 0, errors
