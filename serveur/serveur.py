import socket
import json
import threading

PORT = 7777


# fonction lancée dans un thread pour chaque agent connecté
def gerer_agent(conn, adresse):
    print("agent connecte :", adresse)

    # on lit les messages ligne par ligne
    for ligne in conn.makefile("r", encoding="utf-8"):
        try:
            message = json.loads(ligne)
            print(adresse, "recu :", message)
            reponse = {"type": "ok"}
        except json.JSONDecodeError:
            print(adresse, "message pas valide :", ligne.strip())
            reponse = {"type": "erreur", "code": 400, "message": "JSON invalide"}

        conn.sendall((json.dumps(reponse) + "\n").encode("utf-8"))

    print("agent deconnecte :", adresse)
    conn.close()


serveur = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
serveur.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # pour relancer sans attendre
serveur.bind(("0.0.0.0", PORT))
serveur.listen()
print("serveur en attente sur le port", PORT)

# boucle infinie : le serveur attend les agents en continu
while True:
    conn, adresse = serveur.accept()
    # un thread par agent, comme ça ils peuvent parler en même temps
    t = threading.Thread(target=gerer_agent, args=(conn, adresse))
    t.start()
