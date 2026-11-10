import socket
import urllib.request
import urllib.error
import subprocess
import re
import threading
import time

def udp_daikin_discover():
    print("[*] Envoi du broadcast UDP Daikin sur port 30050...")
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(2.5)
    
    # Broadcast to port 30050
    msg = b"DAIKIN_UDP/common/basic_info"
    found = []
    for bcast in ["255.255.255.255", "192.168.1.255"]:
        try:
            sock.sendto(msg, (bcast, 30050))
        except Exception as e:
            pass

    start = time.time()
    while time.time() - start < 3.0:
        try:
            data, addr = sock.recvfrom(2048)
            print(f"[+] Reçu réponse Daikin UDP de {addr}: {data.decode('utf-8', errors='ignore')}")
            found.append((addr[0], data.decode('utf-8', errors='ignore')))
        except socket.timeout:
            break
        except Exception as e:
            break
    sock.close()
    return found

def get_arp_ips():
    print("[*] Analyse de la table ARP locale...")
    res = subprocess.run(["arp", "-a"], capture_output=True, text=True)
    ips = []
    for line in res.stdout.splitlines():
        match = re.search(r'(192\.168\.1\.\d+)\s+([0-9a-fA-F-]+)\s+(\w+)', line)
        if match:
            ip, mac, typ = match.groups()
            if typ.lower() == 'dynamique' or typ.lower() == 'dynamic':
                ips.append((ip, mac))
    return ips

def probe_http_daikin(ip):
    urls = [
        f"http://{ip}/common/basic_info",
        f"http://{ip}/aircon/get_sensor_info",
        f"http://{ip}/aircon/get_control_info"
    ]
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'DaikinClient'})
            with urllib.request.urlopen(req, timeout=1.2) as response:
                if response.status == 200:
                    body = response.read().decode('utf-8', errors='ignore')
                    if "ret=OK" in body or "type=aircon" in body:
                        return url, body
        except Exception:
            pass
    return None

def main():
    print("=== RECHERCHE CLIMATISEURS DAIKIN ===")
    udp_results = udp_daikin_discover()
    
    arp_ips = get_arp_ips()
    print(f"[*] Trouvé {len(arp_ips)} IP dynamiques dans la table ARP.")
    
    daikin_http_devices = []
    
    def check_ip(ip_info):
        ip, mac = ip_info
        res = probe_http_daikin(ip)
        if res:
            daikin_http_devices.append((ip, mac, res[0], res[1]))

    threads = []
    for item in arp_ips:
        t = threading.Thread(target=check_ip, args=(item,))
        t.start()
        threads.append(t)
    
    for t in threads:
        t.join()
        
    print("\n=== RÉSULTATS DÉCOUVERTE ===")
    if not udp_results and not daikin_http_devices:
        print("[-] Aucun appareil Daikin avec API HTTP locale standard (BRP069A/B) trouvé directement.")
        print("[*] Liste des IP actives sur le réseau pour vérification :")
        for ip, mac in arp_ips:
            print(f"    - IP: {ip} | MAC: {mac}")
    else:
        for ip, mac, url, body in daikin_http_devices:
            print(f"[!] Climatiseur Daikin trouvé sur {ip} (MAC: {mac}) !")
            print(f"    URL: {url}")
            print(f"    Réponse: {body}\n")

if __name__ == "__main__":
    main()
