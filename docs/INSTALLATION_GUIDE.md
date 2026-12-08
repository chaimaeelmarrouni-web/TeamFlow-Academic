# Installation et configuration de l'équipe

## Prérequis

Le script fourni cible macOS avec Python 3.10+, Bash et `lsof`. Git est requis pour cloner le dépôt. Les dépendances Python sont dans `requirements.txt`.

## Cloner et lancer le projet

Remplacez `URL_GITHUB_DU_GROUPE` par l'URL communiquée par le responsable :

```bash
git clone URL_GITHUB_DU_GROUPE
cd TeamFlow-Academic
cp .env.example .env
./start.sh
```

Chaque membre garde son propre `.env`, non suivi par Git. Le modèle `.env.example` contient les variables locales nécessaires, sans mot de passe ni jeton : adresse hôte, ports, URL Redis, option de cookie sécurisé et chemin SQLite.

`start.sh` crée `.venv` si nécessaire, installe les dépendances Python et démarre l'interface statique ainsi que FastAPI. Le premier démarrage de l'API appelle `initialize_database()`, qui crée les tables absentes au chemin indiqué par `DATABASE_PATH` (par défaut `data/teamflow_academic.db`). Aucune commande de remise à zéro n'est nécessaire. La base n'est pas partagée par Git : chaque membre s'inscrit dans sa propre base locale.

## Ports fixes

- Frontend HTML statique : `http://127.0.0.1:3010`
- API FastAPI : `http://127.0.0.1:8010`
- Swagger, accès technique direct : `http://127.0.0.1:8010/docs`
- Redis facultatif : `redis://127.0.0.1:6380/0`

Les ports ne sont pas remplacés automatiquement. `start.sh` vérifie 8010 et 3010 avant le démarrage et n'arrête aucun processus existant.

## Redis facultatif

Redis n'est pas requis pour l'authentification, les tâches, les projets ou les notifications. SQLite reste la source permanente des données et le tableau de bord fonctionne sans serveur Redis. Pour tester le cache et les événements Pub/Sub, installez Redis séparément et démarrez-le dans un terminal :

```bash
redis-server --port 6380
```

Conservez `REDIS_URL=redis://127.0.0.1:6380/0` dans votre `.env` local. Le dépôt ne contient pas de serveur ou de conteneur Redis.

## Tests

```bash
source .venv/bin/activate
pytest -q
```

Les tests utilisent des bases temporaires sous `tests/`; ils ne réinitialisent pas la base locale `data/teamflow_academic.db`. En déploiement HTTPS, configurez `COOKIE_SECURE=true` dans votre `.env`.

## Dépannage

- **Port occupé** : lisez le message du script; libérez le port 8010 ou 3010 manuellement, puis relancez. TeamFlow ne tue aucun autre processus.
- **Redis indisponible** : vérifiez que le serveur local écoute sur 6380 et que `REDIS_URL` est correcte ; le reste de l'application continue avec SQLite.
- **Dépendances** : `start.sh` les installe à chaque lancement dans `.venv` depuis `requirements.txt`.
