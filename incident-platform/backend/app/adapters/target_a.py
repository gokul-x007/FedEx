"""Fixed-capability, streamed, read-only Target A telemetry adapters."""
from __future__ import annotations
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from urllib.parse import urlsplit
import httpx
from app.models.telemetry import parse_telemetry_event

AdapterName = Literal["read_metrics", "read_logs", "read_traces", "read_change_events", "read_heartbeats", "read_service_health"]
_PATHS: Mapping[AdapterName, str] = {"read_metrics":"/v1/telemetry/metrics", "read_logs":"/v1/telemetry/logs", "read_traces":"/v1/telemetry/traces", "read_change_events":"/v1/telemetry/change-events", "read_heartbeats":"/v1/telemetry/heartbeats", "read_service_health":"/v1/telemetry/service-health"}
APPROVED_BRIDGE_URL = "http://telemetry-bridge:8010"
MAX_RESPONSE_BYTES = 512_000
class AdapterError(RuntimeError): pass

class DependencyEdgeContract(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_service_id: UUID
    source: str = Field(min_length=1, max_length=150)
    destination_service_id: UUID
    destination: str = Field(min_length=1, max_length=150)
    provenance: Literal["simulator_configuration"]

    @model_validator(mode="after")
    def distinct_services(self):
        if self.source_service_id == self.destination_service_id:
            raise ValueError("Dependency endpoints must differ.")
        return self

class DependencyServiceContract(BaseModel):
    model_config = ConfigDict(extra="forbid")
    service_id: UUID
    name: str = Field(min_length=1, max_length=150)
    type: str = Field(min_length=1, max_length=80)

class DependencyResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    simulated: Literal[True]
    target_id: UUID
    provenance: Literal["simulator_configuration"]
    services: list[DependencyServiceContract] = Field(max_length=100)
    edges: list[DependencyEdgeContract] = Field(max_length=100)

    @model_validator(mode="after")
    def consistent_services(self):
        services = {service.service_id: service.name for service in self.services}
        if len(services) != len(self.services):
            raise ValueError("Duplicate dependency service.")
        if any(services.get(edge.source_service_id) != edge.source or services.get(edge.destination_service_id) != edge.destination for edge in self.edges):
            raise ValueError("Dependency endpoint metadata is inconsistent.")
        return self
def validate_bridge_url(value: str) -> str:
    p = urlsplit(value)
    if (p.scheme,p.hostname,p.port,p.path,p.query,p.fragment,p.username,p.password) != ("http","telemetry-bridge",8010,"","","",None,None): raise AdapterError("Telemetry bridge destination is not approved.")
    return value.rstrip("/")
@dataclass(frozen=True)
class ReadOnlyTargetAAdapters:
    bridge_base_url: str = APPROVED_BRIDGE_URL
    timeout_seconds: float = 3.0
    max_events: int = 100
    def __post_init__(self) -> None:
        object.__setattr__(self,"bridge_base_url",validate_bridge_url(self.bridge_base_url))
        if not 1 <= self.max_events <= 100 or not 0 < self.timeout_seconds <= 10: raise AdapterError("Invalid bounded adapter configuration.")
    def read(self, capability: AdapterName, client: httpx.Client | None = None) -> list[dict[str, Any]]:
        if capability not in _PATHS: raise AdapterError("Unsupported read-only adapter capability.")
        own = client is None; client = client or httpx.Client(timeout=self.timeout_seconds, follow_redirects=False); raw = bytearray()
        try:
            with client.stream("GET", self.bridge_base_url + _PATHS[capability], params={"limit":self.max_events}) as response:
                if response.status_code != 200: raise AdapterError("Target telemetry source unavailable.")
                for chunk in response.iter_bytes():
                    raw.extend(chunk)
                    if len(raw) > MAX_RESPONSE_BYTES: raise AdapterError("Target telemetry response exceeds allowed size.")
            body = json.loads(raw)
            if not isinstance(body,dict) or not isinstance(body.get("events"),list): raise AdapterError("Target telemetry response is malformed.")
            return [parse_telemetry_event(item).model_dump(mode="json") for item in body["events"][:self.max_events]]
        except AdapterError: raise
        except (httpx.HTTPError,ValueError,json.JSONDecodeError) as exc: raise AdapterError("Target telemetry read failed.") from exc
        finally:
            if own: client.close()
    def read_metrics(self,client=None): return self.read("read_metrics",client)
    def read_logs(self,client=None): return self.read("read_logs",client)
    def read_traces(self,client=None): return self.read("read_traces",client)
    def read_change_events(self,client=None): return self.read("read_change_events",client)
    def read_heartbeats(self,client=None): return self.read("read_heartbeats",client)
    def read_service_health(self,client=None): return self.read("read_service_health",client)
    def read_dependencies(self, client: httpx.Client) -> DependencyResponse:
        raw = bytearray()
        try:
            with client.stream("GET", self.bridge_base_url + "/v1/dependencies", timeout=self.timeout_seconds) as response:
                if response.status_code != 200: raise AdapterError("Target dependency source unavailable.")
                for chunk in response.iter_bytes():
                    raw.extend(chunk)
                    if len(raw) > MAX_RESPONSE_BYTES: raise AdapterError("Target dependency response exceeds allowed size.")
            return DependencyResponse.model_validate_json(raw)
        except AdapterError: raise
        except (httpx.HTTPError, ValidationError, ValueError) as exc:
            raise AdapterError("Target dependency read failed.") from exc
