import urllib.request
import urllib.error
import ssl
import json
import urllib.parse

# Bypass SSL check if needed
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

ips = ["192.168.1.52", "192.168.1.88", "192.168.1.79", "192.168.1.27"]
paths = [
    "/common/basic_info",
    "/aircon/get_sensor_info",
    "/aircon/get_control_info",
    "/aircon/get_model_info"
]

print("=== TEST REQUETES HTTP SUR DAIKIN ===")
for ip in ips:
    print(f"\n--- Testing IP: {ip} ---")
    for proto in ["http", "https"]:
        for path in paths:
            url = f"{proto}://{ip}{path}"
            req = urllib.request.Request(url, headers={'User-Agent': 'DaikinClient'})
            try:
                with urllib.request.urlopen(req, context=ctx, timeout=1.5) as resp:
                    data = resp.read().decode('utf-8', errors='ignore')
                    print(f"[{resp.status}] {url} -> {data}")
            except urllib.error.HTTPError as e:
                print(f"[HTTP {e.code}] {url} -> {e.reason}")
                headers = dict(e.headers)
                print(f"   Headers: {headers}")
            except Exception as e:
                # print(f"[ERR] {url} -> {e}")
                pass
