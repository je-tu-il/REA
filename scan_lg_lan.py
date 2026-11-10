import socket
import time

def scan_ssdp():
    msg = (
        "M-SEARCH * HTTP/1.1\r\n"
        "HOST: 239.255.255.250:1900\r\n"
        'MAN: "ssdp:discover"\r\n'
        "MX: 2\r\n"
        "ST: ssdp:all\r\n\r\n"
    ).encode("utf-8")

    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.settimeout(2.0)
    try:
        # Bind or set interface for multicast
        s.bind(("0.0.0.0", 0))
        # Send broadcast to 255.255.255.255 as fallback too
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.sendto(msg, ("239.255.255.250", 1900))
        s.sendto(msg, ("255.255.255.255", 1900))
    except Exception as e:
        print(f"Error sending SSDP: {e}")
        return []

    found = []
    start = time.time()
    while time.time() - start < 2.5:
        try:
            data, addr = s.recvfrom(4096)
            text = data.decode("latin1", errors="ignore")
            # print(f"Raw from {addr}: {text[:100]}")
            if any(k in text.lower() for k in ["lg", "lge", "thinq", "aircon", "hvac", "smartthinq"]):
                print(f"[+] Found LG/Smart candidate at {addr[0]}")
                found.append({"ip": addr[0], "raw": text})
        except socket.timeout:
            break
        except Exception:
            break
    s.close()
    return found

if __name__ == "__main__":
    print("=== Scanning LAN SSDP for LG devices ===")
    results = scan_ssdp()
    print(f"Total found: {len(results)}")
