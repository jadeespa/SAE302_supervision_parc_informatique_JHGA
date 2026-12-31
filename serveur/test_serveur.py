import socket
import time

client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
client.connect(("127.0.0.1", 7777))

# un bon message puis un mauvais
client.sendall(b'{"type": "mesure", "cpu": 12.5, "ram": 60.1, "disque": 45.0}\n')
print(client.recv(1024).decode())

# on attend 5 secondes pour avoir le temps de lancer un 2e test en meme temps
time.sleep(5)

client.sendall(b'pas du json\n')
print(client.recv(1024).decode())

client.close()
