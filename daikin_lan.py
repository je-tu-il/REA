import socket
import time
import urllib.parse
import re

def discover_lan_units(timeout=2.0):
    """
    Broadcasts UDP query to port 30050 to discover all Daikin units on the local network.
    Parses the response strings into structured dictionaries.
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(0.5)

    msg = b"DAIKIN_UDP/common/basic_info"
    broadcast_addrs = ["255.255.255.255", "192.168.1.255"]
    for bcast in broadcast_addrs:
        try:
            sock.sendto(msg, (bcast, 30050))
        except Exception:
            pass

    devices = {}
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            data, addr = sock.recvfrom(2048)
            raw_text = data.decode("utf-8", errors="ignore")
            ip = addr[0]
            
            # Parse key=value pairs
            parsed = {}
            for item in raw_text.split(","):
                if "=" in item:
                    k, v = item.split("=", 1)
                    parsed[k.strip()] = v.strip()

            # Decode URL-encoded name (e.g. %43%68%61%6d%62%72%65%20%4a%75%6c%65%73 -> Chambre Jules)
            raw_name = parsed.get("name", "")
            name = urllib.parse.unquote(raw_name) if raw_name else f"Daikin ({ip})"

            mac = parsed.get("mac", "")
            if mac and len(mac) == 12:
                # Format MAC as AA:BB:CC:DD:EE:FF
                formatted_mac = ":".join(mac[i:i+2] for i in range(0, 12, 2)).upper()
            else:
                formatted_mac = mac

            comm_err = int(parsed.get("comm_err", 0))
            is_healthy = (comm_err == 0 and parsed.get("protocol") == "DGC")
            
            devices[ip] = {
                "ip": ip,
                "name": name,
                "mac": formatted_mac,
                "raw_mac": mac,
                "firmware": parsed.get("ver", "Unknown").replace("_", "."),
                "protocol": parsed.get("protocol", "Unknown"),
                "adp_kind": parsed.get("adp_kind", "Unknown"),
                "comm_err": comm_err,
                "is_healthy": is_healthy,
                "ssid": parsed.get("ssid", ""),
                "type": parsed.get("type", ""),
                "cdev": parsed.get("cdev", ""),
                "last_seen": int(time.time()),
                "raw_response": raw_text
            }
        except socket.timeout:
            continue
        except Exception:
            break
            
    sock.close()
    return list(devices.values())

if __name__ == "__main__":
    units = discover_lan_units(2.5)
    print(f"Trouvé {len(units)} appareils :")
    for u in sorted(units, key=lambda x: x['name']):
        print(f" - {u['name']} ({u['ip']}) | Santé: {'OK' if u['is_healthy'] else 'ERREUR 251'}")
