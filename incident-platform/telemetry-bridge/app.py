"""Fixed GET-only bridge; Target A destination is fail-closed at startup."""
from __future__ import annotations
import os
import json
from urllib.parse import urlsplit
import httpx
from fastapi import FastAPI, HTTPException, Query
APPROVED_TARGET = "http://target-a-shop-api:8001/observability/telemetry"
_TYPES={"metrics":"metric","logs":"log","traces":"trace","change-events":"change","heartbeats":"heartbeat","service-health":"service_health"}
MAX_RESPONSE_BYTES = 512_000
def target_url() -> str:
    value=os.getenv("TARGET_OBSERVABILITY_URL",APPROVED_TARGET); p=urlsplit(value)
    if (p.scheme,p.hostname,p.port,p.path,p.query,p.fragment,p.username,p.password)!=("http","target-a-shop-api",8001,"/observability/telemetry","","",None,None): raise RuntimeError("Unapproved Target A observability destination.")
    return value
TARGET=target_url(); app=FastAPI(title="Target A read-only telemetry bridge")
DEPENDENCIES_TARGET = "http://target-a-shop-api:8001/observability/dependencies"
@app.get("/health")
def health(): return {"status":"ok","scope":"read_only_bridge"}
@app.get("/v1/dependencies")
def dependencies():
    try:
        raw = bytearray()
        with httpx.stream("GET", DEPENDENCIES_TARGET, timeout=3.0, follow_redirects=False) as response:
            response.raise_for_status()
            for chunk in response.iter_bytes():
                if len(raw) + len(chunk) > MAX_RESPONSE_BYTES:
                    raise HTTPException(502, "Dependency response exceeds allowed size.")
                raw.extend(chunk)
        body = json.loads(raw)
    except (httpx.HTTPError, ValueError):
        raise HTTPException(503, "Target dependency source unavailable.") from None
    if not isinstance(body, dict) or not isinstance(body.get("edges"), list) or len(body["edges"]) > 100:
        raise HTTPException(502, "Malformed target dependency response.")
    return body
@app.get("/v1/telemetry/{kind}")
def telemetry(kind:str,limit:int=Query(100,ge=1,le=100)):
    if kind not in _TYPES: raise HTTPException(404,"Unknown fixed telemetry endpoint.")
    try:
        raw = bytearray()
        with httpx.stream("GET", TARGET, params={"event_type":_TYPES[kind],"limit":limit}, timeout=3.0, follow_redirects=False) as response:
            response.raise_for_status()
            for chunk in response.iter_bytes():
                if len(raw) + len(chunk) > MAX_RESPONSE_BYTES:
                    raise HTTPException(502, "Telemetry response exceeds allowed size.")
                raw.extend(chunk)
        body = json.loads(raw)
    except (httpx.HTTPError,ValueError): raise HTTPException(503,"Target observability source unavailable.") from None
    if not isinstance(body,dict) or not isinstance(body.get("events"),list): raise HTTPException(502,"Malformed target observability response.")
    return {"events":body["events"][:limit]}
