# TP – Injection NoSQL sur une API de connexion

**Jour 2 – Exigence J2-04**  
**Formation :** MongoDB et Redis – Mastère 1 Développement  
**Établissement :** ITIS Évry  
**Formateur :** ALIMOU DIALLO

## 1. Objectifs pédagogiques

Cet exercice permet de comprendre et de reproduire une vulnérabilité d'injection NoSQL dans une API d'authentification utilisant MongoDB.

Les étudiants devront :

- Comprendre le fonctionnement des opérateurs MongoDB.
- Reproduire une attaque par injection NoSQL.
- Identifier les erreurs dans une API vulnérable.
- Corriger le mécanisme d'authentification.
- Rejouer les attaques après correction.
- Vérifier la sécurité avec des tests automatisés.

## 2. Architecture du projet

```text
ITIS/
├── .venv/
├── docker-compose.yml
├── api_injection/
│   ├── app_vulnerable.py
│   ├── app_securisee.py
│   ├── attaque.py
│   ├── db.py
│   ├── seed_users.py
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── README.md
│   └── tests/
│       ├── conftest.py
│       └── test_injection.py
```

### Rôle des fichiers

| Fichier | Description |
|---|---|
| app_vulnerable.py | API volontairement vulnérable (port 5001) |
| app_securisee.py | API corrigée (port 5002) |
| attaque.py | Script de reproduction des attaques |
| db.py | Connexion à MongoDB |
| seed_users.py | Création des comptes de démonstration |
| tests/ | Tests automatisés avec Pytest |

## 3. Prérequis

- Ubuntu 22.04 ou supérieur.
- Python 3.10 ou supérieur.
- Docker et Docker Compose.
- MongoDB démarré depuis le projet ITIS.

L'exercice utilise les collections `users_demo` et `users_secure`. Il ne modifie pas les collections QueenBee `hives`, `inspections` et `measures`.

## 4. Démarrage de MongoDB

Ouvrir un terminal et revenir à la racine du projet :

```bash
cd ~/Desktop/ITIS
```

Démarrer les conteneurs :

```bash
docker compose up -d
```

Vérifier leur état :

```bash
docker compose ps
```

Vérifier MongoDB :

```bash
docker exec queenbee-mongodb mongosh --quiet --eval 'db.runCommand({ping: 1})'
```

Résultat attendu :

```text
{ ok: 1 }
```

## 5. Création de l'environnement Python

Depuis la racine du projet ITIS :

```bash
cd ~/Desktop/ITIS
```

Créer l'environnement virtuel :

```bash
python3 -m venv .venv
```

Activer l'environnement :

```bash
source .venv/bin/activate
```

Le préfixe `(.venv)` doit apparaître dans le terminal.

Accéder au dossier de l'exercice :

```bash
cd ~/Desktop/ITIS/api_injection
```

## 6. Installation des dépendances

Installer les dépendances principales :

```bash
pip install -r requirements.txt
```

Installer les dépendances de développement et de test :

```bash
pip install -r requirements-dev.txt
```

Vérifier les installations :

```bash
pip list
```

Les principaux packages attendus sont :

- Flask
- PyMongo
- Requests
- Pytest
- Mongomock

## 7. Initialisation des comptes de démonstration

Exécuter :

```bash
python seed_users.py
```

Résultat attendu :

```text
3 comptes créés dans users_demo (clair) et users_secure (hachés).
Comptes : admin, coordinateur1, apiculteur1
```

Deux collections sont utilisées :

- `users_demo` : comptes de démonstration avec mots de passe en clair.
- `users_secure` : comptes avec mots de passe hachés.

Ces données sont exclusivement destinées à l'exercice pédagogique.

## 8. Reproduire l'attaque sur l'API vulnérable

### Terminal 1 : démarrer l'API vulnérable

Depuis le dossier `api_injection` :

```bash
python app_vulnerable.py
```

L'API démarre sur :

```text
http://127.0.0.1:5001
```

Garder ce terminal ouvert.

### Terminal 2 : lancer les attaques

Ouvrir un deuxième terminal Ubuntu :

```bash
cd ~/Desktop/ITIS/api_injection
source ~/Desktop/ITIS/.venv/bin/activate
```

Exécuter le script :

```bash
python attaque.py
```

Le script réalise cinq scénarios :

| Scénario | Description | Résultat attendu |
|---|---|---|
| 0 | Connexion légitime | HTTP 200 |
| 1 | Mauvais mot de passe | HTTP 401 |
| 2 | Injection avec `$ne` sur le mot de passe | HTTP 200 |
| 3 | Injection avec `$ne` sur les deux champs | HTTP 200 |
| 4 | Injection avec `$regex` | HTTP 200 |

Résultat attendu :

```text
3 attaque(s) réussie(s) sur 3.
```

### Comprendre la vulnérabilité

Exemple de requête malveillante :

```json
{
  "login": "admin",
  "mot_de_passe": {
    "$ne": null
  }
}
```

L'opérateur `$ne` signifie « différent de ».

Lorsque l'application utilise directement cet objet dans le filtre MongoDB, l'attaquant peut contourner le contrôle du mot de passe.

Observer les journaux du terminal 1 : ils affichent le filtre MongoDB exécuté.

## 9. Corriger la vulnérabilité

Arrêter l'API vulnérable dans le terminal 1 :

```text
CTRL + C
```

L'objectif est de corriger l'application en respectant les règles suivantes :

1. Vérifier que le corps de la requête est un objet JSON.
2. Rejeter les clés commençant par `$`, y compris dans les objets et tableaux imbriqués.
3. Vérifier que le login et le mot de passe sont des chaînes non vides et de longueur limitée.
4. Rechercher l'utilisateur dans MongoDB à partir du login uniquement.
5. Vérifier le mot de passe côté application avec son hachage.
6. Renvoyer le même message en cas de login inconnu ou de mot de passe incorrect.

Le fichier `app_securisee.py` contient une version de référence corrigée.

## 10. Rejouer les attaques sur l'API sécurisée

### Terminal 1 : démarrer l'API sécurisée

```bash
cd ~/Desktop/ITIS/api_injection
source ~/Desktop/ITIS/.venv/bin/activate
python app_securisee.py
```

L'API démarre sur :

```text
http://127.0.0.1:5002
```

Garder ce terminal ouvert.

### Terminal 2 : rejouer les attaques

```bash
cd ~/Desktop/ITIS/api_injection
source ~/Desktop/ITIS/.venv/bin/activate
python attaque.py http://127.0.0.1:5002
```

Résultats attendus :

| Scénario | Résultat attendu |
|---|---|
| Connexion légitime | HTTP 200 |
| Mauvais mot de passe | HTTP 401 |
| Injection `$ne` | HTTP 400 |
| Injection sur les deux champs | HTTP 400 |
| Injection `$regex` | HTTP 400 |

Bilan attendu :

```text
0 attaque(s) réussie(s) sur 3.
```

Les connexions légitimes continuent de fonctionner et les trois attaques sont bloquées.

## 11. Exécuter les tests automatisés

Depuis le dossier `api_injection`, avec l'environnement virtuel activé :

```bash
python -m pytest -q
```

Résultat attendu :

```text
..................... [100%]
21 passed
```

Les tests utilisent une base MongoDB simulée avec Mongomock. Il n'est donc pas nécessaire de démarrer Docker pour exécuter Pytest.

## 12. Comparaison avant et après correction

| Scénario | API vulnérable (5001) | API sécurisée (5002) |
|---|---:|---:|
| Connexion légitime | 200 | 200 |
| Mauvais mot de passe | 401 | 401 |
| Injection `$ne` | 200 | 400 |
| Injection sur les deux champs | 200 | 400 |
| Injection `$regex` | 200 | 400 |

La correction permet de conserver les connexions légitimes tout en bloquant les injections NoSQL.

## 13. Livrables attendus

Pour valider l'exercice J2-04, fournir :

- La preuve de connexion sur l'API vulnérable.
- Les résultats des trois attaques réussies sur l'API vulnérable.
- Les résultats des trois attaques bloquées sur l'API sécurisée.
- Les modifications apportées au code.
- Le résultat des tests automatisés Pytest.

## 14. Sécurité et précautions

**Attention :** l'API vulnérable est volontairement conçue pour être attaquée dans un environnement local.

- Ne jamais déployer `app_vulnerable.py` en production.
- Ne pas exposer les ports 5001 et 5002 sur un réseau public.
- Ne pas utiliser de vrais comptes ou mots de passe.
- Conserver les données de démonstration séparées des données métier QueenBee.

## 15. Pour aller plus loin

- Ajouter un mécanisme de blocage après cinq échecs de connexion avec Redis (Jour 3).
- Utiliser Pydantic pour valider les entrées de l'API.
- Appliquer les mêmes règles de validation à l'API d'inspection QueenBee.
- Ajouter des tests de sécurité supplémentaires.
