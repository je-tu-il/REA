import urllib.request

req = urllib.request.Request("http://192.168.1.52/")
try:
    with urllib.request.urlopen(req, timeout=3) as resp:
        content = resp.read().decode('utf-8', errors='ignore')
        with open("e:/Reste/PROJET_PERSO/REA/index_response.html", "w", encoding="utf-8") as f:
            f.write(content)
        print(f"Downloaded {len(content)} bytes of HTML!")
        print("First 500 chars:")
        print(content[:500])
except Exception as e:
    print(f"Error: {e}")
