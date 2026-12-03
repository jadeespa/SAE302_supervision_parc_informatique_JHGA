# Protocole agent / serveur

SAE 3.02 - Supervision d'un parc informatique - groupe JHGA

Ici on explique comment les agents et le serveur communiquent : quels messages ils s'envoient, dans quel ordre, et ce qui se passe en cas d'erreur. L'agent et le serveur doivent suivre ces règles pour se comprendre.

## 1. Les bases

- Protocole : TCP
- Port : 7777 (on peut le changer dans la config)
- Les messages sont en JSON, encodés en UTF-8
- Un message = une ligne, qui se termine par `\n`
- Un message ne doit pas dépasser 4096 octets

On a choisi TCP parce que l'agent envoie ses mesures seulement toutes les 30 secondes, donc garder une connexion ouverte ne coûte presque rien. Avec TCP, les messages arrivent forcément, dans le bon ordre, et on n'a pas à gérer les pertes nous-mêmes. Si on perdait des mesures (avec UDP par exemple), un agent pourrait être affiché hors ligne alors qu'il marche, ou on pourrait rater un dépassement de seuil. Et comme la connexion reste ouverte, l'agent n'a besoin de s'authentifier qu'une fois au début.

Pourquoi un message par ligne : TCP envoie les données en continu, il ne sépare pas les messages. Le serveur a donc besoin d'un repère pour savoir où un message s'arrête. On utilise le retour à la ligne : le serveur lit jusqu'au `\n` puis il décode le JSON.

## 2. Comment se passe une connexion

```
AGENT                                   SERVEUR
  |  ---- connexion TCP (port 7777) ---->  |
  |  ---- auth ------------------------->  |  vérifie identifiant + secret
  |  <--- auth_ok ----------------------   |
  |                                        |
  |  ---- mesure ----------------------->  |  enregistre en base
  |  <--- ok ---------------------------   |
  |        (toutes les 30 secondes)        |
  |  ---- mesure ----------------------->  |
  |  <--- ok ---------------------------   |
  |                 ...                    |
  |  ---- deconnexion ------------------>  |  (si l'agent s'arrête normalement)
```

- L'agent doit d'abord envoyer `auth`. Tant qu'il n'est pas authentifié, le serveur n'accepte pas ses mesures.
- Le serveur répond à chaque message, soit `ok` / `auth_ok`, soit `erreur`.
- C'est le serveur qui met la date et l'heure sur chaque mesure quand il la reçoit. Comme ça toutes les dates viennent de la même horloge, même si un PC n'est pas à l'heure.

## 3. Messages de l'agent

Chaque message a un champ `type` qui dit de quel message il s'agit.

**auth** : l'agent se présente au serveur.

```json
{"type": "auth", "identifiant": "pc-accueil", "secret": "le_secret_de_l_agent"}
```

L'identifiant doit exister dans la table `agents`. Le secret est lu dans le fichier `.env` de l'agent, il n'est jamais écrit dans le code.

**mesure** : l'agent envoie ses valeurs, en pourcentage (entre 0 et 100).

```json
{"type": "mesure", "cpu": 23.5, "ram": 61.2, "disque": 48.0}
```

**deconnexion** : l'agent prévient qu'il s'arrête (par exemple avec Ctrl+C).

```json
{"type": "deconnexion"}
```

## 4. Réponses du serveur

Authentification réussie :

```json
{"type": "auth_ok"}
```

Mesure bien reçue et enregistrée :

```json
{"type": "ok"}
```

Problème :

```json
{"type": "erreur", "code": 401, "message": "identifiant ou secret incorrect"}
```

## 5. Codes d'erreur

On a repris des codes qui ressemblent à ceux de HTTP pour que ce soit facile à retenir.

| Code | Quand | Que fait le serveur |
|---|---|---|
| 400 | message mal formé : JSON invalide, champ manquant, type inconnu, valeur pas entre 0 et 100, message trop long | envoie l'erreur et garde la connexion |
| 401 | identifiant inconnu ou mauvais secret | envoie l'erreur puis ferme la connexion |
| 403 | l'agent envoie une mesure sans s'être authentifié | envoie l'erreur et garde la connexion |
| 500 | problème côté serveur, par exemple la base de données ne répond pas | envoie l'erreur et garde la connexion (la mesure est perdue) |

Pour le 401 on ferme la connexion parce que l'agent n'a pas le droit de parler au serveur. Pour les autres erreurs, l'agent est légitime, donc on le laisse continuer.

## 6. Cas particuliers

- Si un agent se coupe sans prévenir (PC éteint, câble débranché), le serveur voit que la connexion est fermée et arrête le thread de cet agent. Les autres agents ne sont pas touchés.
- Si le serveur ne reçoit rien d'un agent pendant 90 secondes (3 envois ratés), l'agent est affiché hors ligne dans l'interface. On se base sur la colonne `derniere_vue` de la base.
- Si le serveur ne répond pas, l'agent réessaie de se connecter de temps en temps (si on a le temps de coder la reconnexion automatique).
- Si un agent se reconnecte, le serveur accepte la nouvelle connexion normalement.

## 7. Exemple

`->` = l'agent envoie, `<-` = le serveur répond

```
-> {"type": "auth", "identifiant": "pc-accueil", "secret": "xxxxx"}
<- {"type": "auth_ok"}
-> {"type": "mesure", "cpu": 12.0, "ram": 54.3, "disque": 47.9}
<- {"type": "ok"}
-> {"type": "mesure", "cpu": 150, "ram": 54.1, "disque": 47.9}
<- {"type": "erreur", "code": 400, "message": "cpu doit être entre 0 et 100"}
-> {"type": "mesure", "cpu": 15.2, "ram": 55.0, "disque": 47.9}
<- {"type": "ok"}
-> {"type": "deconnexion"}
```
