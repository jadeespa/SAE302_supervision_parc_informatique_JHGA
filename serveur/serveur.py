import socket
import json
import threading
import os
from datetime import datetime
from werkzeug.security import check_password_hash, generate_password_hash
from dotenv import load_dotenv

load_dotenv()   #lit le fichier .env et met ses variables dans os.environ

PORT = 7777
TAILLE_MAX = 4096   #taille max d'un message (voir le protocole)

#comme dans app.py : True = agents de test, False = vraie base MariaDB
USE_MOCK_DATA = True

#connexion à la base (le mot de passe est dans le .env, pas dans le code)
DB_CONFIG = {
    "host": "127.0.0.1",
    "user": "supervision",
    "password": os.environ.get("DB_PASSWORD", ""),   #lu dans le fichier .env
    "database": "supervision"
}

#agent de test pour le mode démo : identifiant pc-test, secret secret123
AGENTS_TEST = {
    "pc-test": {"id": 1, "mdp_agent": generate_password_hash("secret123")}
}


def connexion_bdd():
    import mysql.connector
    return mysql.connector.connect(**DB_CONFIG)


# vérifie l'identifiant et le secret, renvoie l'id de l'agent si c'est bon, sinon None
def verifier_agent(identifiant, secret):
    if USE_MOCK_DATA:
        agent = AGENTS_TEST.get(identifiant)
    else:
        conn = connexion_bdd()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id, mdp_agent FROM agents WHERE identifiant = %s", (identifiant,))
        agent = cursor.fetchone()
        cursor.close()
        conn.close()

    #même fonction que Gabriel utilise dans app.py pour les mots de passe
    if agent and check_password_hash(agent["mdp_agent"], secret):
        return agent["id"]
    return None


# enregistre une mesure en base et met à jour la date de dernière vue de l'agent
def enregistrer_mesure(agent_id, message):
    maintenant = datetime.now()   # c'est le serveur qui met l'heure (voir le protocole)

    if USE_MOCK_DATA:
        print("   (mode test) mesure de l'agent", agent_id, "a", maintenant.strftime("%H:%M:%S"))
        return

    conn = connexion_bdd()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO mesures (agent_id, datage, cpu, ram, disque) VALUES (%s, %s, %s, %s, %s)",
        (agent_id, maintenant, message["cpu"], message["ram"], message["disque"])
    )
    cursor.execute("UPDATE agents SET vue = %s WHERE id = %s", (maintenant, agent_id))
    conn.commit()
    cursor.close()
    conn.close()


#vérifie que cpu, ram et disque sont bien des nombres entre 0 et 100
def mesure_valide(message):
    for cle in ["cpu", "ram", "disque"]:
        valeur = message.get(cle)
        if not isinstance(valeur, (int, float)) or not 0 <= valeur <= 100:
            return False
    return True


# envoie un message JSON à l'agent (une ligne qui finit par \n)
def envoyer(conn, message):
    conn.sendall((json.dumps(message) + "\n").encode("utf-8"))


def erreur(conn, code, texte):
    envoyer(conn, {"type": "erreur", "code": code, "message": texte})


# fonction lancée dans un thread pour chaque agent connecté
def gerer_agent(conn, adresse):
    print("agent connecte :", adresse)
    agent_id = None   # None tant que l'agent ne s'est pas authentifié

    try:
        for ligne in conn.makefile("r", encoding="utf-8"):

            if len(ligne) > TAILLE_MAX:
                erreur(conn, 400, "message trop long")
                continue

            try:
                message = json.loads(ligne)
            except json.JSONDecodeError:
                erreur(conn, 400, "JSON invalide")
                continue

            if not isinstance(message, dict):
                erreur(conn, 400, "le message doit etre un objet JSON")
                continue

            type_msg = message.get("type")

            if type_msg == "auth":
                try:
                    agent_id = verifier_agent(message.get("identifiant"), message.get("secret", ""))
                except Exception as e:
                    print(adresse, "base indisponible :", e)
                    erreur(conn, 500, "base de donnees indisponible")
                    continue
                if agent_id is None:
                    print(adresse, "authentification refusee")
                    erreur(conn, 401, "identifiant ou secret incorrect")
                    break   # on coupe la connexion
                print(adresse, "authentifie, agent id =", agent_id)
                envoyer(conn, {"type": "auth_ok"})

            elif type_msg == "mesure":
                if agent_id is None:
                    erreur(conn, 403, "authentification requise")
                    continue
                if not mesure_valide(message):
                    erreur(conn, 400, "cpu, ram et disque doivent etre entre 0 et 100")
                    continue
                try:
                    enregistrer_mesure(agent_id, message)
                except Exception as e:
                    print(adresse, "base indisponible :", e)
                    erreur(conn, 500, "base de donnees indisponible")
                    continue
                envoyer(conn, {"type": "ok"})

            elif type_msg == "deconnexion":
                break

            else:
                erreur(conn, 400, "type de message inconnu")

    except (ConnectionError, OSError):
        # l'agent s'est coupé sans prévenir (PC éteint, câble débranché...)
        print(adresse, "connexion coupee brutalement")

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
    t = threading.Thread(target=gerer_agent, args=(conn, adresse))
    t.start()
