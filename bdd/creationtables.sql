-- Création de la base
CREATE DATABASE IF NOT EXISTS supervision;
USE supervision;
-- On crée la table des agents
CREATE TABLE IF NOT EXISTS agents (
    id       INT AUTO_INCREMENT PRIMARY KEY,
    identifiant   VARCHAR(15) NOT NULL UNIQUE,
    mdp_agent   VARCHAR(255) NOT NULL, 
    nom_machine   VARCHAR(100),
    vue  DATETIME   --date des dernieres données recu 
);
-- on crée la table des mesures 
CREATE TABLE IF NOT EXISTS mesures (
    id   BIGINT AUTO_INCREMENT PRIMARY KEY, -- on met bigint car yaura beaucoup de ligne ( big -int)
    agent_id    INT NOT NULL,  --quel agent a envoyé la mesure ( clé étrangère)
    datage  DATETIME  NOT NULL,  -- date et heure
    cpu  DECIMAL(5,2) NOT NULL,  ) -- ca veut dire 5 chiffres dont 2 décimal apres la virgule ( 000.00 )           
    ram  DECIMAL(5,2) NOT NULL,              
    disque DECIMAL(5,2) NOT NULL,      
    
    FOREIGN KEY (agent_id) REFERENCES agents(id), 
);
-- création de la table des administrateurs qui se connecte au site
CREATE TABLE IF NOT EXISTS administrateurs (
    id        INT AUTO_INCREMENT PRIMARY KEY,
    login     VARCHAR(50)  NOT NULL UNIQUE,
    mdp_admin  VARCHAR(255) NOT NULL   -- mot de passe haché
);

-- création de la table des seuils d'alerte
CREATE TABLE IF NOT EXISTS seuils (
    id    INT AUTO_INCREMENT PRIMARY KEY,
    metrique    VARCHAR(20)  NOT NULL UNIQUE,       -- genre ya 'cpu', 'ram' ou 'disque'
    valeur_max  DECIMAL(5,2) NOT NULL               -- au-dessus: alerte
);

-- on insère les valeurs de départ des seuils 
INSERT IGNORE INTO seuils (metrique, valeur_max) VALUES
    ('cpu',    90.00),
    ('ram',    80.00),
    ('disque', 80.00);