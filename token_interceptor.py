import json
import os
import time
from mitmproxy import http

CONFIG_FILE = os.path.join(os.path.dirname(__file__), "daikin_config.json")

class DaikinTokenInterceptor:
    def __init__(self):
        print("="*60)
        print("   DAIKIN TOKEN SNIFFER ACTIF (Port 8080)")
        print("   En attente d'une requête de l'application Onecta...")
        print("="*60)

    def request(self, flow: http.HTTPFlow) -> None:
        host = flow.request.pretty_host
        auth_header = flow.request.headers.get("Authorization", "")
        
        if "daikineurope.com" in host and auth_header.startswith("Bearer "):
            token = auth_header.replace("Bearer ", "").strip()
            print(f"\n[+] TOKEN CAPTURÉ DEPUIS LA REQUÊTE VERS {host} !")
            self._save_token(access_token=token)

    def response(self, flow: http.HTTPFlow) -> None:
        host = flow.request.pretty_host
        path = flow.request.path
        
        # Check if this is the token endpoint response
        if "daikineurope.com" in host and ("token" in path or "oidc" in path):
            try:
                data = json.loads(flow.response.text)
                if "access_token" in data:
                    print(f"\n[+] RÉPONSE OIDC / TOKEN CAPTURÉE !")
                    access = data.get("access_token")
                    refresh = data.get("refresh_token")
                    expires_in = data.get("expires_in", 3600)
                    self._save_token(access_token=access, refresh_token=refresh, expires_in=expires_in)
            except Exception:
                pass

    def _save_token(self, access_token: str, refresh_token: str = None, expires_in: int = 86400):
        config = {}
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    config = json.load(f)
            except Exception:
                pass
        
        tokens = config.get("tokens", {}) or {}
        tokens["access_token"] = access_token
        if refresh_token:
            tokens["refresh_token"] = refresh_token
        tokens["expires_at"] = time.time() + expires_in
        
        config["tokens"] = tokens
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)

        print("[+] Jeton enregistré avec succès dans daikin_config.json !")
        print("[+] Le dashboard va immédiatement prendre le contrôle de vos climatisations !\n")

addons = [
    DaikinTokenInterceptor()
]
