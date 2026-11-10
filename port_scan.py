import socket
import concurrent.futures

ip = "192.168.1.52"
open_ports = []

def scan_port(p):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.5)
    try:
        if s.connect_ex((ip, p)) == 0:
            return p
    except:
        pass
    finally:
        s.close()
    return None

ports_to_scan = list(range(1, 1024)) + [8000, 8080, 8443, 8888, 9000, 10000, 30000, 30050, 49152, 49153, 49154, 49155]

print(f"Scanning {ip}...")
with concurrent.futures.ThreadPoolExecutor(max_workers=50) as executor:
    for res in executor.map(scan_port, ports_to_scan):
        if res:
            print(f"[+] Port {res} is OPEN!")
            open_ports.append(res)

print("Scan finished. Open ports:", open_ports)
