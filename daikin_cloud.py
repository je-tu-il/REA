import json
import os
import time
import aiohttp
import asyncio
from typing import Optional, Dict, Any, List

CONFIG_FILE = os.path.join(os.path.dirname(__file__), "daikin_config.json")
ONECTA_AUTH_URL = "https://idp.onecta.daikineurope.com/v1/oidc/authorize"
ONECTA_TOKEN_URL = "https://idp.onecta.daikineurope.com/v1/oidc/token"
ONECTA_API_BASE = "https://api.onecta.daikineurope.com/v1"

class DaikinCloudManager:
    def __init__(self):
        self.config = self._load_config()

    def _load_config(self) -> dict:
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {
            "client_id": "",
            "client_secret": "",
            "redirect_uri": "http://localhost:8000/auth/callback",
            "tokens": None
        }

    def save_config(self):
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(self.config, f, indent=2)

    def set_credentials(self, client_id: str, client_secret: str, redirect_uri: str = "http://localhost:8000/auth/callback"):
        self.config["client_id"] = client_id.strip()
        self.config["client_secret"] = client_secret.strip()
        self.config["redirect_uri"] = redirect_uri.strip()
        self.save_config()

    def get_auth_url(self) -> str:
        client_id = self.config.get("client_id", "")
        redirect_uri = self.config.get("redirect_uri", "http://localhost:8000/auth/callback")
        if not client_id:
            return ""
        scope = "openid onecta:basic.integration"
        import urllib.parse
        params = {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "scope": scope
        }
        return f"{ONECTA_AUTH_URL}?{urllib.parse.urlencode(params)}"

    async def exchange_code(self, code: str) -> bool:
        client_id = self.config.get("client_id")
        client_secret = self.config.get("client_secret")
        redirect_uri = self.config.get("redirect_uri")
        if not client_id or not client_secret:
            raise ValueError("Client ID et Client Secret requis")

        data = {
            "grant_type": "authorization_code",
            "client_id": client_id,
            "client_secret": client_secret,
            "code": code,
            "redirect_uri": redirect_uri
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(ONECTA_TOKEN_URL, data=data) as resp:
                if resp.status != 200:
                    text = await resp.text()
                    raise RuntimeError(f"Erreur échange code token ({resp.status}): {text}")
                tokens = await resp.json()
                tokens["expires_at"] = time.time() + tokens.get("expires_in", 3600) - 60
                self.config["tokens"] = tokens
                self.save_config()
                return True

    async def get_valid_access_token(self) -> Optional[str]:
        self.config = self._load_config()
        tokens = self.config.get("tokens")
        if not tokens or not tokens.get("access_token"):
            return None

        # Check if expired
        expires_at = tokens.get("expires_at", 0)
        if time.time() >= expires_at:
            # Need refresh
            refresh_token = tokens.get("refresh_token")
            if not refresh_token:
                return None
            try:
                await self._refresh_token(refresh_token)
                tokens = self.config.get("tokens")
            except Exception as e:
                print(f"[!] Erreur rafraîchissement token: {e}")
                return None

        return self.config.get("tokens", {}).get("access_token")

    async def _refresh_token(self, refresh_token: str):
        client_id = self.config.get("client_id")
        client_secret = self.config.get("client_secret")
        data = {
            "grant_type": "refresh_token",
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(ONECTA_TOKEN_URL, data=data) as resp:
                if resp.status != 200:
                    text = await resp.text()
                    raise RuntimeError(f"Erreur rafraîchissement token ({resp.status}): {text}")
                new_tokens = await resp.json()
                new_tokens["expires_at"] = time.time() + new_tokens.get("expires_in", 3600) - 60
                if "refresh_token" not in new_tokens:
                    new_tokens["refresh_token"] = refresh_token
                self.config["tokens"] = new_tokens
                self.save_config()

    async def get_devices(self) -> List[Dict[str, Any]]:
        token = await self.get_valid_access_token()
        if not token:
            return []

        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json"
        }
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{ONECTA_API_BASE}/gateway-devices", headers=headers) as resp:
                if resp.status != 200:
                    text = await resp.text()
                    print(f"[!] Erreur récupération devices ({resp.status}): {text}")
                    return []
                raw_devices = await resp.json()

        parsed_list = []
        for dev in raw_devices:
            parsed = self._parse_device(dev)
            if parsed:
                parsed_list.append(parsed)
        return parsed_list

    def _parse_device(self, dev: dict) -> Optional[dict]:
        dev_id = dev.get("id")
        # Management points
        mps = dev.get("managementPoints", [])
        climate_mp = None
        for mp in mps:
            mp_type = mp.get("managementPointType", "")
            embed_id = mp.get("embeddedId", "")
            if "climateControl" in mp_type or "climateControl" in embed_id:
                climate_mp = mp
                break

        # Name
        name = dev.get("description", "")
        for mp in mps:
            if "name" in mp:
                name_val = mp["name"].get("value")
                if name_val:
                    name = name_val
                    break

        if not climate_mp:
            # Fallback if no climate mp
            return {
                "id": dev_id,
                "name": name or f"Appareil {dev_id}",
                "online": dev.get("isCloudConnected", True),
                "has_climate": False,
                "raw": dev
            }

        mp_id = climate_mp.get("embeddedId") or climate_mp.get("id")

        # onOffMode
        power = "off"
        if "onOffMode" in climate_mp:
            power = climate_mp["onOffMode"].get("value", "off")

        # operationMode
        mode = "cooling"
        if "operationMode" in climate_mp:
            mode = climate_mp["operationMode"].get("value", "cooling")

        # Sensory data
        room_temp = None
        outdoor_temp = None
        if "sensoryData" in climate_mp:
            sd = climate_mp["sensoryData"].get("value", {})
            if isinstance(sd, dict):
                room_temp = sd.get("roomTemperature", {}).get("value")
                outdoor_temp = sd.get("outdoorTemperature", {}).get("value")

        # Temperature setpoint
        target_temp = 21.0
        if "temperatureControl" in climate_mp:
            tc = climate_mp["temperatureControl"].get("value", {})
            if isinstance(tc, dict):
                op_modes = tc.get("operationModes", {})
                current_mode_setpoints = op_modes.get(mode, {}).get("setpoints", {})
                rt = current_mode_setpoints.get("roomTemperature", {}).get("value")
                if rt is not None:
                    target_temp = rt

        # Fan speed
        fan_speed = "auto"
        if "fanControl" in climate_mp:
            fc = climate_mp["fanControl"].get("value", {})
            if isinstance(fc, dict):
                current_fan = fc.get("operationModes", {}).get(mode, {}).get("fanSpeed", {})
                cm = current_fan.get("currentMode", "auto")
                if cm == "auto":
                    fan_speed = "auto"
                elif cm == "fixed":
                    fan_speed = current_fan.get("fixed", {}).get("value", 1)

        return {
            "id": dev_id,
            "management_point_id": mp_id,
            "name": name or f"Climatiseur {dev_id}",
            "online": dev.get("isCloudConnected", True),
            "has_climate": True,
            "power": power, # "on" or "off"
            "mode": mode, # cooling, heating, auto, dry, fanOnly
            "room_temperature": room_temp,
            "outdoor_temperature": outdoor_temp,
            "target_temperature": target_temp,
            "fan_speed": fan_speed,
            "raw": dev
        }

    async def patch_characteristic(self, gateway_id: str, mp_id: str, characteristic: str, value: Any, path: str = None) -> bool:
        token = await self.get_valid_access_token()
        if not token:
            raise RuntimeError("Non authentifié à Daikin Onecta")

        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        body = {"value": value}
        if path:
            body["path"] = path

        url = f"{ONECTA_API_BASE}/gateway-devices/{gateway_id}/management-points/{mp_id}/characteristics/{characteristic}"
        async with aiohttp.ClientSession() as session:
            async with session.patch(url, headers=headers, json=body) as resp:
                if resp.status not in (200, 204):
                    text = await resp.text()
                    raise RuntimeError(f"Erreur PATCH ({resp.status}): {text}")
                return True

    async def set_power(self, gateway_id: str, mp_id: str, power: str) -> bool:
        # power: "on" or "off"
        return await self.patch_characteristic(gateway_id, mp_id, "onOffMode", power)

    async def set_mode(self, gateway_id: str, mp_id: str, mode: str) -> bool:
        # mode: "cooling", "heating", "auto", "dry", "fanOnly"
        return await self.patch_characteristic(gateway_id, mp_id, "operationMode", mode)

    async def set_target_temperature(self, gateway_id: str, mp_id: str, mode: str, temperature: float) -> bool:
        # path: /operationModes/{mode}/setpoints/roomTemperature
        path = f"/operationModes/{mode}/setpoints/roomTemperature"
        return await self.patch_characteristic(gateway_id, mp_id, "temperatureControl", round(float(temperature), 1), path=path)

    async def set_fan_speed(self, gateway_id: str, mp_id: str, mode: str, speed: Any) -> bool:
        # speed: "auto" or integer 1-5 or "quiet"
        if speed == "auto":
            path = f"/operationModes/{mode}/fanSpeed/currentMode"
            return await self.patch_characteristic(gateway_id, mp_id, "fanControl", "auto", path=path)
        else:
            try:
                val = int(speed)
            except ValueError:
                val = 1
            # set fixed mode then value
            path_mode = f"/operationModes/{mode}/fanSpeed/currentMode"
            await self.patch_characteristic(gateway_id, mp_id, "fanControl", "fixed", path=path_mode)
            path_val = f"/operationModes/{mode}/fanSpeed/fixed/value"
            return await self.patch_characteristic(gateway_id, mp_id, "fanControl", val, path=path_val)

cloud_manager = DaikinCloudManager()
