# SAE302_supervision_parc_informatique_JHGA

Projet réalisé par le groupe JHGA (Groupe Jade, Héloïse, Gabriel et Aliou) dans le cadre de la SAÉ 3.02 du BUT R&T (IUT de Villetaneuse).

Application web de supervision en temps réel des machines d'un réseau
## Installation de MariaDB

Installer MariaDB :
```bash
sudo apt update
sudo apt install mariadb-server
```

Sécuriser l'installation :
```bash
sudo mysql_secure_installation
```

Se connecter à MariaDB :
```bash
sudo mysql
```

Créer l'utilisateur et la base :
```sql
CREATE USER 'supervision'@'localhost' IDENTIFIED BY 'password';
CREATE DATABASE supervision;
GRANT ALL PRIVILEGES ON supervision.* TO 'supervision'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```

Importer les tables :
```bash
mysql -u supervision -p supervision < bdd/creationtables.sql
```