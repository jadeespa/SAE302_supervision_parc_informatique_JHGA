import socket
import json


#envoie un message au serveur et affiche sa réponse
def tester(fichier, client, message):
    if isinstance(message, dict):
        message = json.dumps(message)
    client.sendall((message + "\n").encode("utf-8"))
    print("envoye :", message)
    print("reponse :", fichier.readline().strip())
    print()


def connexion():
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client.connect(("127.0.0.1", 7777))
    return client, client.makefile("r", encoding="utf-8")


# test 1 : un agent avec quelques erreurs au milieu
print("test 1 : bon secret")
client, fichier = connexion()
tester(fichier, client, {"type": "mesure", "cpu": 10, "ram": 50, "disque": 40})       # 403
tester(fichier, client, {"type": "auth", "identifiant": "pc-test", "secret": "secret123"})  # auth_ok
tester(fichier, client, {"type": "mesure", "cpu": 12.5, "ram": 60.1, "disque": 45.0})  # ok
tester(fichier, client, {"type": "mesure", "cpu": 150, "ram": 60.1, "disque": 45.0})   # 400 (valeur)
tester(fichier, client, "pas du json")                                                 # 400 (json)
tester(fichier, client, {"type": "banane"})                                            # 400 (type)
client.sendall(b'{"type": "deconnexion"}\n')
client.close()

# test 2 = un agent avec un mauvais secret
print("test 2 : mauvais secret")
client, fichier = connexion()
tester(fichier, client, {"type": "auth", "identifiant": "pc-test", "secret": "faux"})  # 401
client.close()
