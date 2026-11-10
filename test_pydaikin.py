import asyncio
import logging
from pydaikin.factory import DaikinFactory

logging.basicConfig(level=logging.DEBUG)

async def test_appliance(ip):
    print(f"\n==========================================")
    print(f"--- Testing pydaikin on {ip} ---")
    try:
        appliance = await DaikinFactory(ip)
        print(f"[+] SUCCESS connected to {ip}!")
        print(f"    Type: {type(appliance)}")
        print(f"    MAC: {getattr(appliance, 'mac', 'N/A')}")
        print(f"    Values: {appliance.values}")
        print(f"    Sensors: {getattr(appliance, 'sensor_values', 'N/A')}")
        await appliance.aclose()
        return appliance
    except Exception as e:
        print(f"[-] FAILED to connect to {ip}: {e}")
        return None

async def main():
    test_ips = ["192.168.1.52", "192.168.1.79", "192.168.1.88", "192.168.1.27"]
    for ip in test_ips:
        await test_appliance(ip)

if __name__ == "__main__":
    asyncio.run(main())
