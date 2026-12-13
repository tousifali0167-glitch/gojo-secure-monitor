import hmac, time
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from . import config, db
from .firebase_service import publish_device_status

app = FastAPI(title="GOJO Device Heartbeat API", docs_url=None, redoc_url=None)

class HeartbeatPayload(BaseModel):
    device_id: str = Field(min_length=3, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")
    label: str | None = Field(default=None, max_length=80)
    app_version: str | None = Field(default="", max_length=40)

@app.get("/health")
def health():
    return {"ok": True, "service": "gojo-device-monitor"}

@app.post("/heartbeat")
def receive_heartbeat(payload: HeartbeatPayload, x_api_key: str = Header(default="")):
    if not config.API_SECRET or not hmac.compare_digest(x_api_key, config.API_SECRET):
        raise HTTPException(status_code=401, detail="Unauthorized")
    if not db.device_authorized(payload.device_id):
        raise HTTPException(status_code=403, detail="Device is not registered or authorized")
    now = int(time.time())
    db.heartbeat(payload.device_id, payload.app_version or "", now)
    try:
        publish_device_status(payload.device_id, payload.label or payload.device_id,
                              "online", now, payload.app_version or "")
    except Exception:
        # Local heartbeat is still recorded; Firebase errors are visible in server logs.
        pass
    return {"ok": True, "device_id": payload.device_id, "last_seen": now}
