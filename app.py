import asyncio
import os
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional, Any

from daikin_lan import discover_lan_units
from daikin_cloud import cloud_manager

app = FastAPI(title="Daikin Home Dashboard")

# Cache for LAN devices to avoid spamming network
cached_lan_devices = []
last_lan_scan = 0

class AuthConfigPayload(BaseModel):
    client_id: str
    client_secret: str
    redirect_uri: Optional[str] = "http://localhost:8000/auth/callback"

class ControlPayload(BaseModel):
    gateway_id: str
    mp_id: str
    power: Optional[str] = None # "on" | "off"
    mode: Optional[str] = None # "cooling" | "heating" | "auto" | "dry" | "fanOnly"
    temperature: Optional[float] = None
    fan_speed: Optional[Any] = None

@app.on_event("startup")
async def startup_event():
    # Initial background scan
    global cached_lan_devices, last_lan_scan
    try:
        loop = asyncio.get_event_loop()
        cached_lan_devices = await loop.run_in_executor(None, discover_lan_units, 2.0)
    except Exception as e:
        print(f"LAN Scan error on startup: {e}")

@app.get("/api/lan/devices")
async def get_lan_devices():
    global cached_lan_devices
    return {"devices": cached_lan_devices}

@app.post("/api/lan/scan")
async def trigger_lan_scan():
    global cached_lan_devices
    loop = asyncio.get_event_loop()
    cached_lan_devices = await loop.run_in_executor(None, discover_lan_units, 2.5)
    return {"devices": cached_lan_devices, "count": len(cached_lan_devices)}

@app.get("/api/lan/diagnostics/{ip}")
async def get_lan_diagnostics(ip: str):
    """Detailed diagnostics for a specific unit (especially Arthur 192.168.1.88)"""
    global cached_lan_devices
    target = None
    for d in cached_lan_devices:
        if d["ip"] == ip:
            target = d
            break

    # Fresh quick scan if not in cache
    if not target:
        loop = asyncio.get_event_loop()
        fresh = await loop.run_in_executor(None, discover_lan_units, 2.0)
        for d in fresh:
            if d["ip"] == ip:
                target = d
                break

    if not target:
        return {"ip": ip, "status": "offline", "message": "Aucune réponse UDP reçue sur le port 30050"}

    advice = []
    if target.get("comm_err") == 251:
        advice = [
            "Erreur interne Daikin UA / 251 : Coupure de communication entre le module Wi-Fi (BRP069C) et la carte mère du split.",
            "Action 1 (Recommandée) : Coupez le disjoncteur électrique de la climatisation au tableau général pendant 2 minutes complètes, puis remettez-le.",
            "Action 2 : Vérifiez que l'unité intérieure est bien sous tension et alimentée.",
            "Action 3 : Si l'erreur persiste, inspectez le connecteur blanc S21 à 5 broches reliant le boîtier Wi-Fi à la carte électronique (vérifier faux contact / débranchement)."
        ]
    elif target.get("comm_err") == 0:
        advice = ["Module opérationnel et communicant sans erreur."]

    return {
        "ip": ip,
        "name": target.get("name"),
        "mac": target.get("mac"),
        "firmware": target.get("firmware"),
        "protocol": target.get("protocol"),
        "comm_err": target.get("comm_err"),
        "is_healthy": target.get("is_healthy"),
        "raw_response": target.get("raw_response"),
        "advice": advice
    }

@app.get("/api/auth/status")
async def get_auth_status():
    has_client_id = bool(cloud_manager.config.get("client_id"))
    tokens = cloud_manager.config.get("tokens")
    is_authenticated = bool(tokens and tokens.get("access_token"))
    login_url = cloud_manager.get_auth_url() if has_client_id else ""
    return {
        "has_credentials": has_client_id,
        "is_authenticated": is_authenticated,
        "client_id": cloud_manager.config.get("client_id", ""),
        "redirect_uri": cloud_manager.config.get("redirect_uri", ""),
        "login_url": login_url
    }

import subprocess
import shutil

sniffer_process = None

def find_mitmdump():
    path = shutil.which("mitmdump")
    if path:
        return path
    default_path = os.path.expanduser(
        r"~\AppData\Local\Packages\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\LocalCache\local-packages\Python313\Scripts\mitmdump.exe"
    )
    if os.path.exists(default_path):
        return default_path
    return "mitmdump"

@app.post("/api/sniffer/start")
async def start_sniffer():
    global sniffer_process
    if sniffer_process and sniffer_process.poll() is None:
        return {"status": "already_running", "message": "Le sniffer est déjà actif sur le port 8080."}
    
    mitm_bin = find_mitmdump()
    interceptor_script = os.path.join(os.path.dirname(__file__), "token_interceptor.py")
    cmd = [mitm_bin, "-s", interceptor_script, "--listen-host", "0.0.0.0", "-p", "8080", "-q"]
    
    try:
        sniffer_process = subprocess.Popen(cmd)
        return {"status": "started", "port": 8080, "ip": "192.168.1.164"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/sniffer/stop")
async def stop_sniffer():
    global sniffer_process
    if sniffer_process and sniffer_process.poll() is None:
        sniffer_process.terminate()
        sniffer_process = None
        return {"status": "stopped"}
    return {"status": "not_running"}

@app.get("/api/sniffer/status")
async def get_sniffer_status():
    global sniffer_process
    is_running = bool(sniffer_process and sniffer_process.poll() is None)
    token = await cloud_manager.get_valid_access_token()
    return {
        "running": is_running,
        "has_token": bool(token),
        "ip": "192.168.1.164",
        "port": 8080
    }

@app.post("/api/auth/config")
async def save_auth_config(payload: AuthConfigPayload):
    cloud_manager.set_credentials(payload.client_id, payload.client_secret, payload.redirect_uri)
    return {
        "success": True,
        "login_url": cloud_manager.get_auth_url()
    }

@app.get("/auth/callback")
async def auth_callback(code: Optional[str] = None, error: Optional[str] = None):
    if error:
        return HTMLResponse(f"<h3>Erreur d'authentification Daikin : {error}</h3><p><a href='/'>Retour</a></p>", status_code=400)
    if not code:
        return HTMLResponse("<h3>Code d'autorisation manquant</h3><p><a href='/'>Retour</a></p>", status_code=400)

    try:
        await cloud_manager.exchange_code(code)
        return RedirectResponse(url="/?auth=success")
    except Exception as e:
        return HTMLResponse(f"<h3>Erreur lors de la récupération des jetons : {e}</h3><p><a href='/'>Retour</a></p>", status_code=500)

@app.get("/api/cloud/devices")
async def get_cloud_devices():
    token = await cloud_manager.get_valid_access_token()
    if not token:
        return {"authenticated": False, "devices": []}
    try:
        devices = await cloud_manager.get_devices()
        return {"authenticated": True, "devices": devices}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/cloud/control")
async def control_device(payload: ControlPayload):
    try:
        if payload.power is not None:
            await cloud_manager.set_power(payload.gateway_id, payload.mp_id, payload.power)
        if payload.mode is not None:
            await cloud_manager.set_mode(payload.gateway_id, payload.mp_id, payload.mode)
        if payload.temperature is not None and payload.mode is not None:
            await cloud_manager.set_target_temperature(payload.gateway_id, payload.mp_id, payload.mode, payload.temperature)
        if payload.fan_speed is not None and payload.mode is not None:
            await cloud_manager.set_fan_speed(payload.gateway_id, payload.mp_id, payload.mode, payload.fan_speed)
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/cloud/all-off")
async def turn_all_off():
    devices = await cloud_manager.get_devices()
    results = []
    for d in devices:
        if d.get("has_climate") and d.get("power") == "on":
            try:
                await cloud_manager.set_power(d["id"], d["management_point_id"], "off")
                results.append({"name": d["name"], "success": True})
            except Exception as e:
                results.append({"name": d["name"], "success": False, "error": str(e)})
    return {"results": results}

@app.get("/api/dashboard/overview")
async def get_dashboard_overview():
    """Combines LAN discovered info with Cloud control state"""
    global cached_lan_devices
    cloud_auth = bool(await cloud_manager.get_valid_access_token())
    cloud_devices = []
    if cloud_auth:
        try:
            cloud_devices = await cloud_manager.get_devices()
        except Exception:
            cloud_devices = []

    # Map cloud devices by matching name or MAC
    combined = []
    
    # Keep track of matched cloud ids
    matched_cloud_ids = set()

    for lan in cached_lan_devices:
        matched_cloud = None
        lan_clean_name = lan["name"].lower().strip()
        for cd in cloud_devices:
            cd_clean_name = cd["name"].lower().strip()
            if cd_clean_name in lan_clean_name or lan_clean_name in cd_clean_name:
                matched_cloud = cd
                matched_cloud_ids.add(cd["id"])
                break

        item = {
            "name": lan["name"],
            "lan": lan,
            "cloud": matched_cloud,
            "status": "online" if lan["is_healthy"] else "error_comm_251"
        }
        combined.append(item)

    # Add any cloud devices not matched on LAN
    for cd in cloud_devices:
        if cd["id"] not in matched_cloud_ids:
            combined.append({
                "name": cd["name"],
                "lan": None,
                "cloud": cd,
                "status": "cloud_only"
            })

    return {
        "cloud_authenticated": cloud_auth,
        "units": combined,
        "lan_count": len(cached_lan_devices),
        "cloud_count": len(cloud_devices)
    }

# Mount static files
static_dir = os.path.join(os.path.dirname(__file__), "static")
os.makedirs(static_dir, exist_ok=True)
app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/")
async def root():
    index_file = os.path.join(static_dir, "index.html")
    if os.path.exists(index_file):
        with open(index_file, "r", encoding="utf-8") as f:
            return HTMLResponse(f.read())
    return HTMLResponse("<h1>Daikin Dashboard backend running</h1>")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
