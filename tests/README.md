# Vérification du pipeline

Les tests utilisent PostgreSQL, MongoDB et Redis réels. Ils créent une base SQL,
une base MongoDB et un préfixe Redis nommés `qbtest_<identifiant>`, puis les
suppriment. Ils n'effacent pas les données métier du projet.

Après démarrage des trois bases :

```powershell
docker build --target tests -t queenbee-tests .
docker compose run --rm --no-deps api python -m pip check
```

Pour exécuter l'image de tests, utiliser le réseau du projet et les identifiants
du `.env` :

```powershell
docker run --rm --network itis-mongodb-redis-queenbee_default --env-file .env -e POSTGRES_HOST=postgres -e POSTGRES_PORT=5432 -e MONGO_URI=mongodb://mongodb:27017 -e REDIS_URL=redis://redis:6379/0 queenbee-tests
```

Le nom du réseau peut être différent si `COMPOSE_PROJECT_NAME` est personnalisé.
Les tests couvrent les refus avant insertion, les références, les doublons,
les conflits, les alertes et leur TTL, les bases indisponibles, les scripts,
la documentation OpenAPI et l'audit de données volontairement altérées.
