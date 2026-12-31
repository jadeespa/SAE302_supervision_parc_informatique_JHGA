import os
from dotenv import load_dotenv
load_dotenv()
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
import mysql.connector
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY")

# --- CONFIGURATION ---
# --- FONCTIONS mdp ---

def hacher_mdp(mot_de_passe):
    # transforme le mdp en un hash illisible 
    return generate_password_hash(mot_de_passe)

def verifier_mdp(hash_stocke, mot_de_passe_saisi):
    # renvoie True si c'est bon, False sinon
    return check_password_hash(hash_stocke, mot_de_passe_saisi)

# Passe à False dès que la base MariaDB de Gabriel est accessible sur ton poste/réseau
USE_MOCK_DATA = True

DB_CONFIG = {
    "host": "127.0.0.1",      # IP du serveur MariaDB
    "user": "supervision",    # Utilisateur BDD créé par Gabriel
    "password": os.environ.get("DB_PASSWORD"),   # Mot de passe BDD
    "database": "supervision" # Nom de la base de données
}

# --- DONNÉES SIMULÉES (MODE DÉMO) ---
MOCK_SEUILS = {"cpu": 80.0, "ram": 85.0, "disque": 90.0}

MOCK_AGENTS = [
    {"id": 1, "nom": "PC-SALLE-101", "ip": "192.168.10.11", "os": "Linux Mint 22",
     "vue": datetime.now() - timedelta(seconds=15), "cpu": 24.5, "ram": 48.0, "disque": 52.0},
    {"id": 2, "nom": "SRV-WEB-01", "ip": "192.168.10.20", "os": "Debian 12",
     "vue": datetime.now() - timedelta(seconds=30), "cpu": 91.2, "ram": 62.5, "disque": 70.0},
    {"id": 3, "nom": "PC-ADMIN-04", "ip": "192.168.10.45", "os": "Windows 11",
     "vue": datetime.now() - timedelta(seconds=145), "cpu": 12.0, "ram": 35.0, "disque": 40.0},
]

def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "admin_user" not in session:
            flash("Connexion administrateur requise pour modifier les seuils.", "error")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function

def evaluer_statut(agent, seuils):
    ecart = (datetime.now() - agent["vue"]).total_seconds()
    if ecart > 90:
        return "HORS LIGNE", f"Silencieux depuis {int(ecart)}s (> 90s)"
    alertes = []
    if agent["cpu"] is not None and agent["cpu"] > seuils["cpu"]:
        alertes.append(f"CPU {agent['cpu']}% > {seuils['cpu']}%")
    if agent["ram"] is not None and agent["ram"] > seuils["ram"]:
        alertes.append(f"RAM {agent['ram']}% > {seuils['ram']}%")
    if agent["disque"] is not None and agent["disque"] > seuils["disque"]:
        alertes.append(f"Disque {agent['disque']}% > {seuils['disque']}%")
    if alertes:
        return "ALERTE", " | ".join(alertes)
    return "OK", "Nominal"

# --- ROUTES ---

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        identifiant = request.form.get("identifiant", "").strip()
        mot_de_passe = request.form.get("mot_de_passe", "")

        if USE_MOCK_DATA:
            # Compte de test en mode simulation : admin / admin
            if identifiant == "admin" and mot_de_passe == "admin":
                session["admin_user"] = identifiant
                return redirect(url_for("dashboard"))
            flash("Identifiants invalides (essai démo : admin / admin).", "error")
        else:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM administrateurs WHERE login = %s", (identifiant,))
            admin = cursor.fetchone()
            cursor.close()
            conn.close()

            # Vérifie le hash (ou le mot de passe en clair si Gabriel n'a pas encore haché)
            if admin and verifier_mdp(admin["mdp_admin"], mot_de_passe):
                session["admin_user"] = admin["login"]
                return redirect(url_for("dashboard"))
            flash("Identifiant ou mot de passe incorrect.", "error")

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.pop("admin_user", None)
    return redirect(url_for("dashboard"))

@app.route("/")
def dashboard():
    if USE_MOCK_DATA:
        seuils = MOCK_SEUILS
        agents_bruts = MOCK_AGENTS
    else:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT metrique, valeur_max FROM seuils")
        rows = cursor.fetchall()
        seuils = {row["metrique"]: float(row["valeur_max"]) for row in rows}

        cursor.execute("""
            -- "c'est une abbréviation pour mesures et agents"
            SELECT a.id, a.nom_machine, a.vue, m.cpu, m.ram, m.disque -- c'est une abbréviation pour mesures et agents
            FROM agents a
            LEFT JOIN mesures m ON m.id = (
                SELECT id FROM mesures WHERE agent_id = a.id ORDER BY datage DESC LIMIT 1
            )
            ORDER BY a.nom_machine ASC
        """)
        agents_bruts = cursor.fetchall()
        cursor.close()
        conn.close()

    agents = []
    stats = {"total": len(agents_bruts), "ok": 0, "alerte": 0, "hors_ligne": 0}
    for ag in agents_bruts:
        statut, detail = evaluer_statut(ag, seuils)
        ag_copy = dict(ag)
        ag_copy["statut"] = statut
        ag_copy["detail"] = detail
        agents.append(ag_copy)
        if statut == "OK":
            stats["ok"] += 1
        elif statut == "ALERTE":
            stats["alerte"] += 1
        else:
            stats["hors_ligne"] += 1

    return render_template("dashboard.html", agents=agents, seuils=seuils, stats=stats)

@app.route("/seuils", methods=["POST"])
@login_required
def update_seuils():
    cpu = float(request.form.get("cpu", 80))
    ram = float(request.form.get("ram", 85))
    disque = float(request.form.get("disque", 90))

    if USE_MOCK_DATA:
        MOCK_SEUILS.update({"cpu": cpu, "ram": ram, "disque": disque})
    else:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE seuils SET valeur_max = %s WHERE metrique = 'cpu'", (cpu,))
        cursor.execute("UPDATE seuils SET valeur_max = %s WHERE metrique = 'ram'", (ram,))
        cursor.execute("UPDATE seuils SET valeur_max = %s WHERE metrique = 'disque'", (disque,))
        conn.commit()
        cursor.close()
        conn.close()

    flash("Seuils d'alerte mis à jour.", "success")
    return redirect(url_for("dashboard"))

@app.route("/agent/<int:agent_id>")
def historique_agent(agent_id):
    if USE_MOCK_DATA:
        agent = next((a for a in MOCK_AGENTS if a["id"] == agent_id), None)
        if not agent:
            return "Agent introuvable", 404
        mesures = [
            {"datage": datetime.now() - timedelta(minutes=i*2),
             "cpu": round(max(5, agent["cpu"] - i*2.1), 1),
             "ram": round(max(10, agent["ram"] - i*1.3), 1),
             "disque": agent["disque"]}
            for i in range(10)
        ]
    else:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM agents WHERE id = %s", (agent_id,))
        agent = cursor.fetchone()
        if not agent:
            cursor.close()
            conn.close()
            return "Agent introuvable", 404

        cursor.execute("""
            SELECT datage, cpu, ram, disque
            FROM mesures
            WHERE agent_id = %s
            ORDER BY datage DESC
            LIMIT 50
        """, (agent_id,))
        mesures = cursor.fetchall()
        cursor.close()
        conn.close()

    return render_template("historique.html", agent=agent, mesures=mesures)

@app.route("/register", methods=["GET", "POST"])
@login_required
def register():
    if request.method == "POST":
        # on récupère ce que l'utilisateur a tapé
        login = request.form.get("login", "").strip()
        mdp = request.form.get("mot_de_passe", "")

        # on vérifie que les champs ne sont pas vides
        if not login or not mdp:
            flash("Login et mot de passe requis.", "error")
            return redirect(url_for("register"))

        # on hache le mot de passe avec notre fonction
        mdp_hache = hacher_mdp(mdp)

        # on insère dans la base
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO administrateurs (login, mdp_admin) VALUES (%s, %s)",
                (login, mdp_hache)
            )
            conn.commit()
            flash("Administrateur créé.", "success")
        except mysql.connector.IntegrityError:
            # si le login existe déjà en base
            flash("Ce login existe déjà.", "error")
        finally:
            cursor.close()
            conn.close()

        return redirect(url_for("login"))

    # si GET, on affiche le formulaire
    return render_template("register.html")

@app.route("/register_agent", methods=["GET", "POST"])
@login_required
def register_agent():
    if request.method == "POST":
        identifiant = request.form.get("identifiant", "").strip()
        secret = request.form.get("secret", "")
        nom_machine = request.form.get("nom_machine", "").strip()

        if not identifiant or not secret:
            flash("Identifiant et secret requis.", "error")
            return redirect(url_for("register_agent"))

        secret_hache = hacher_mdp(secret)

        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO agents (identifiant, mdp_agent, nom_machine) VALUES (%s, %s, %s)",
                (identifiant, secret_hache, nom_machine)
            )
            conn.commit()
            flash("Agent créé.", "success")
        except mysql.connector.IntegrityError:
            flash("Cet identifiant existe déjà.", "error")
        finally:
            cursor.close()
            conn.close()

        return redirect(url_for("dashboard"))

    return render_template("register_agent.html")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True)
