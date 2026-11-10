import socket

s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.settimeout(2.0)
s.connect(("192.168.1.52", 80))
request = b"GET / HTTP/1.1\r\nHost: 192.168.1.52\r\nUser-Agent: Mozilla/5.0\r\nAccept: */*\r\n\r\n"
s.sendall(request)
data = s.recv(4096)
print("=== RESPONSE FOR GET / ===")
print(data.decode('latin1'))
s.close()
