import socket
import json

PORT = 7777

serveur = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
serveur.bind(("0.0.0.0", PORT))
serveur.listen()
print("serveur en attente sur le port", PORT)

conn, adresse = serveur.accept()
print("agent connecte :", adresse)

# on lit les messages ligne par ligne
for ligne in conn.makefile("r", encoding="utf-8"):
    try:
        message = json.loads(ligne)
        print("recu :", message)
        reponse = {"type": "ok"}
    except json.JSONDecodeError:
        print("message pas valide :", ligne.strip())
        reponse = {"type": "erreur", "code": 400, "message": "JSON invalide"}

    conn.sendall((json.dumps(reponse) + "\n").encode("utf-8"))

print("agent deconnecte")
conn.close()