import os
import asyncio
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional, Any

from lg_client import lg_manager

app = FastAPI(title="LG Climate ThinQ Dashboard")

# Simulated devices for demo/test mode if no real account is connected yet
demo_devices = [
    {
        "id": "demo-lg-dualcool-01",
        "name": "Salon — LG DualCool",
        "model": "S12EQ",
        "mac": "LG:AC:3C:BD:3E:11",
        "online": True,
        "is_on": True,
        "current_temp": 22.5,
        "target_temp": 21.0,
        "mode": "COOL",
        "fan_speed": "AUTO",
        "jet_mode": False,
        "power_watts": 420
    },
    {
        "id": "demo-lg-artcool-02",
        "name": "Chambre — LG ArtCool Mirror",
        "model": "AC09BQ",
        "mac": "LG:AC:3C:BD:3E:22",
        "online": True,
        "is_on": False,
        "current_temp": 21.0,
        "target_temp": 20.0,
        "mode": "HEAT",
        "fan_speed": "LOW",
        "jet_mode": False,
        "power_watts": 0
    }
]

class CallbackPayload(BaseModel):
    callback_url: str

class ControlPayload(BaseModel):
    device_id: str
    power: Optional[bool] = None
    temperature: Optional[float] = None
    mode: Optional[str] = None
    fan_speed: Optional[str] = None

@app.get("/api/status")
async def get_status():
    is_auth = lg_manager.is_authenticated()
    login_url = lg_manager.get_login_url()
    return {
        "authenticated": is_auth,
        "login_url": login_url,
        "country": lg_manager.country,
        "language": lg_manager.language
    }

@app.get("/api/auth/url")
async def get_auth_url():
    return {"url": lg_manager.get_login_url()}

@app.post("/api/auth/login-callback")
async def login_with_callback(payload: CallbackPayload):
    url = payload.callback_url.strip()
    if not url:
        raise HTTPException(status_code=400, detail="URL de redirection manquante")
    try:
        lg_manager.authenticate_with_callback_url(url)
        return {"success": True, "message": "Authentification LG ThinQ réussie !"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Erreur d'authentification : {str(e)}")

@app.post("/api/auth/logout")
async def logout():
    lg_manager.logout()
    return {"success": True}

@app.get("/api/devices")
async def get_devices():
    if lg_manager.is_authenticated():
        try:
            loop = asyncio.get_event_loop()
            devices = await loop.run_in_executor(None, lg_manager.get_devices)
            return {"authenticated": True, "devices": devices}
        except Exception as e:
            return {"authenticated": True, "devices": [], "error": str(e)}
    else:
        # Return demo devices so the interface is fully interactive
        return {"authenticated": False, "devices": demo_devices, "is_demo": True}

@app.post("/api/device/control")
async def control_device(payload: ControlPayload):
    if not lg_manager.is_authenticated():
        # Update demo device in-memory
        for d in demo_devices:
            if d["id"] == payload.device_id:
                if payload.power is not None:
                    d["is_on"] = payload.power
                    d["power_watts"] = 380 if payload.power else 0
                if payload.temperature is not None:
                    d["target_temp"] = payload.temperature
                if payload.mode is not None:
                    d["mode"] = payload.mode.upper()
                if payload.fan_speed is not None:
                    d["fan_speed"] = payload.fan_speed.upper()
                return {"success": True, "device": d, "demo": True}
        raise HTTPException(status_code=404, detail="Appareil démo introuvable")

    # Real hardware control
    try:
        loop = asyncio.get_event_loop()
        dev_id = payload.device_id

        if payload.power is not None:
            await loop.run_in_executor(None, lg_manager.set_power, dev_id, payload.power)
        if payload.temperature is not None:
            await loop.run_in_executor(None, lg_manager.set_temperature, dev_id, payload.temperature)
        if payload.mode is not None:
            await loop.run_in_executor(None, lg_manager.set_mode, dev_id, payload.mode)
        if payload.fan_speed is not None:
            await loop.run_in_executor(None, lg_manager.set_fan_speed, dev_id, payload.fan_speed)

        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/all-off")
async def turn_all_off():
    if not lg_manager.is_authenticated():
        for d in demo_devices:
            d["is_on"] = False
            d["power_watts"] = 0
        return {"success": True, "count": len(demo_devices)}

    devices = lg_manager.get_devices()
    loop = asyncio.get_event_loop()
    for d in devices:
        if d.get("is_on"):
            try:
                await loop.run_in_executor(None, lg_manager.set_power, d["id"], False)
            except Exception:
                pass
    return {"success": True}

# Static files & single-page app
static_dir = os.path.join(os.path.dirname(__file__), "lg_static")
os.makedirs(static_dir, exist_ok=True)
app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/")
async def root():
    index_file = os.path.join(static_dir, "index.html")
    if os.path.exists(index_file):
        with open(index_file, "r", encoding="utf-8") as f:
            return HTMLResponse(f.read())
    return HTMLResponse("<h1>LG Climate Dashboard backend running</h1>")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("lg_app:app", host="0.0.0.0", port=8001, reload=True)
