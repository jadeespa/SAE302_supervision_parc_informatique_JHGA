import os
import psutil


# fonction qui récupère le cpu, la ram et le disque de la machine
def recuperer_mesures():

    # cpu en % (on attend 1 seconde sinon la valeur est fausse au début)
    cpu = psutil.cpu_percent(interval=1)

    # ram utilisée en %
    ram = psutil.virtual_memory().percent

    # le disque s'appelle pas pareil sur windows et linux
    if os.name == "nt":   # nt = windows
        chemin = "C:\\"
    else:
        chemin = "/"    #linux
    disque = psutil.disk_usage(chemin).percent

    # on renvoie les 3 valeurs, avec les mêmes noms que dans le protocole
    return {"cpu": cpu, "ram": ram, "disque": disque}


# pour tester quand on lance ce fichier ça affiche les mesures
if __name__ == "__main__":
    print(recuperer_mesures())
