from datetime import datetime, timedelta
from flask import Flask, render_template, request, redirect, url_for

app = Flask(__name__)

# Passe à False dès que la base MariaDB est prête et alimentée
USE_MOCK_DATA = True
DELAI_HORS_LIGNE_SEC = 90  # ~3 envois de 30s selon la note de cadrage

# Configuration MariaDB (à adapter selon l'environnement de l'équipe)
DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "",
    "database": "supervision",
}


def get_db_connection():
    import mysql.connector
    return mysql.connector.connect(**DB_CONFIG)


def evaluer_agent(agent: dict, seuils: dict) -> dict:
    """Calcule l'état d'un agent : 'hors_ligne', 'alerte' ou 'ok'."""
    maintenant = datetime.now()
    derniere_vue = agent.get("vue")

    # Vérification agent silencieux (> 90s)
    if derniere_vue is None:
        return {**agent, "etat": "hors_ligne", "motif": "Aucune donnée reçue", "alertes": []}

    ecart_sec = (maintenant - derniere_vue).total_seconds()
    if ecart_sec > DELAI_HORS_LIGNE_SEC:
        return {
            **agent,
            "etat": "hors_ligne",
            "motif": f"Silencieux depuis {int(ecart_sec)}s",
            "alertes": [],
        }

    # Vérification des seuils CPU / RAM / Disque
    alertes = []
    for metrique in ("cpu", "ram", "disque"):
        valeur = agent.get(metrique)
        seuil = seuils.get(metrique)
        if valeur is not None and seuil is not None and float(valeur) > float(seuil):
            alertes.append(f"{metrique.upper()} ({valeur}% > {seuil}%)")

    if alertes:
        return {
            **agent,
            "etat": "alerte",
            "motif": " / ".join(alertes),
            "alertes": alertes,
        }

    return {**agent, "etat": "ok", "motif": "Fonctionnement normal", "alertes": []}


def charger_donnees():
    if USE_MOCK_DATA:
        seuils = {"cpu": 90.0, "ram": 80.0, "disque": 80.0}
        maintenant = datetime.now()
        agents_bruts = [
            {
                "id": 1,
                "identifiant": "agent-01",
                "nom_machine": "srv-web-01",
                "vue": maintenant - timedelta(seconds=15),
                "cpu": 42.50,
                "ram": 61.20,
                "disque": 55.00,
            },
            {
                "id": 2,
                "identifiant": "agent-02",
                "nom_machine": "pc-compta-04",
                "vue": maintenant - timedelta(seconds=20),
                "cpu": 94.10,
                "ram": 83.40,
                "disque": 49.00,
            },
            {
                "id": 3,
                "identifiant": "agent-03",
                "nom_machine": "srv-backup-01",
                "vue": maintenant - timedelta(seconds=130),
                "cpu": 18.00,
                "ram": 40.00,
                "disque": 72.00,
            },
        ]
        return agents_bruts, seuils

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT metrique, valeur_max FROM seuils")
    seuils = {row["metrique"]: float(row["valeur_max"]) for row in cursor.fetchall()}

    # Récupère la dernière mesure de chaque agent
    requete = """
        SELECT
            a.id,
            a.identifiant,
            a.nom_machine,
            a.vue,
            m.cpu,
            m.ram,
            m.disque,
            m.datage
        FROM agents a
        LEFT JOIN mesures m ON m.id = (
            SELECT m2.id
            FROM mesures m2
            WHERE m2.agent_id = a.id
            ORDER BY m2.datage DESC, m2.id DESC
            LIMIT 1
        )
        ORDER BY a.id ASC
    """
    cursor.execute(requete)
    agents_bruts = cursor.fetchall()

    cursor.close()
    conn.close()
    return agents_bruts, seuils


@app.route("/", methods=["GET", "POST"])
def dashboard():
    agents_bruts, seuils = charger_donnees()

    # Modification rapide des seuils depuis l'interface
    if request.method == "POST":
        for metrique in ("cpu", "ram", "disque"):
            nouvelle_val = request.form.get(f"seuil_{metrique}")
            if nouvelle_val:
                seuils[metrique] = float(nouvelle_val)
                if not USE_MOCK_DATA:
                    conn = get_db_connection()
                    cursor = conn.cursor()
                    cursor.execute(
                        "UPDATE seuils SET valeur_max = %s WHERE metrique = %s",
                        (seuils[metrique], metrique),
                    )
                    conn.commit()
                    cursor.close()
                    conn.close()
        return redirect(url_for("dashboard"))

    agents_evalues = [evaluer_agent(a, seuils) for a in agents_bruts]
    nb_alertes = sum(1 for a in agents_evalues if a["etat"] == "alerte")
    nb_hors_ligne = sum(1 for a in agents_evalues if a["etat"] == "hors_ligne")

    return render_template(
        "dashboard.html",
        agents=agents_evalues,
        seuils=seuils,
        nb_alertes=nb_alertes,
        nb_hors_ligne=nb_hors_ligne,
        delai_hors_ligne=DELAI_HORS_LIGNE_SEC,
        mode_demo=USE_MOCK_DATA,
    )


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
