import http.client
import json

ip = "192.168.1.52"

endpoints = [
    # Legacy & variations
    "/aircon/get_control_info",
    "/aircon/get_sensor_info",
    "/aircon/get_model_info",
    "/common/basic_info",
    "/common/get_datetime",
    "/common/reboot",
    # DSIoT endpoints
    "/dsiot",
    "/dsiot/multireq",
    "/dsiot/edge",
    "/dsiot/edge.adp_i",
    "/dsiot/edge/adr_0100",
    # Unit AP / provisioning / setup
    "/unit_ap",
    "/unit_ap/basic_info",
    "/unit_ap/get_control_info",
    "/config",
    "/setting",
    "/status",
    "/info",
    "/api",
    "/api/v1",
    "/api/status",
    "/device",
    "/net",
    "/network",
    "/wifi",
    "/wlan",
    "/daikin",
    "/system",
    # License & files
    "/license",
    "/license.html",
    "/legal.html",
    "/index.html"
]

print(f"=== FUZZING ENDPOINTS ON {ip}:80 ===")

for ep in endpoints:
    for method in ["GET", "POST"]:
        try:
            conn = http.client.HTTPConnection(ip, 80, timeout=1.0)
            conn.request(method, ep, headers={"User-Agent": "DaikinMobileApp/5.0", "Accept": "*/*"})
            resp = conn.getresponse()
            body = resp.read(256).decode('latin1', errors='ignore').strip()
            if resp.status != 404:
                print(f"[!] [{resp.status}] {method} {ep} -> {body[:80]}")
            conn.close()
        except Exception as e:
            pass
print("Fuzzing finished.")
