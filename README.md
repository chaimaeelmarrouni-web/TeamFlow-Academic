# TeamFlow-Academic

Plateforme pédagogique de gestion d'études et de collaboration en équipe. Le navigateur utilise HTML/CSS/JavaScript Vanilla, l'API FastAPI valide les échanges, SQLite conserve les données et Redis peut accélérer le tableau de bord ou diffuser des événements.

## Installation pour l'équipe

Prérequis vérifiés par le script de lancement : macOS, Python 3.10 ou plus récent, Bash et `lsof`. Git est nécessaire pour cloner le dépôt.

```bash
git clone URL_GITHUB_DU_GROUPE
cd TeamFlow-Academic
cp .env.example .env
./start.sh
```

Remplacez `URL_GITHUB_DU_GROUPE` par l'URL fournie par le responsable du dépôt. Chaque membre crée ainsi son propre `.env` local ; ce fichier n'est pas versionné. Le script crée `.venv` si nécessaire, installe les dépendances de `requirements.txt`, puis démarre l'interface et l'API.

À la première exécution, FastAPI appelle `initialize_database()` et crée les tables dans le fichier local `data/teamflow_academic.db`, selon `DATABASE_PATH` dans `.env`. Ce fichier SQLite n'est pas inclus dans Git. Chaque membre dispose donc de sa propre base et crée son compte depuis l'écran d'inscription ; aucun compte ni donnée de développement n'est partagé par le dépôt.

## Redis facultatif

Redis n'est pas nécessaire pour utiliser les fonctions principales : le tableau de bord retombe sur ses requêtes SQLite si Redis est indisponible. Pour tester le cache et Pub/Sub, installez un serveur Redis local séparément puis lancez-le sur le port configuré :

```bash
redis-server --port 6380
```

Gardez ce terminal ouvert. L'application utilise alors `REDIS_URL=redis://127.0.0.1:6380/0`. Aucune configuration Redis ne doit être ajoutée au dépôt pour une installation locale.

## Adresses locales

- Interface : http://127.0.0.1:3010
- API FastAPI : http://127.0.0.1:8010
- Documentation technique Swagger : http://127.0.0.1:8010/docs
- Redis facultatif : `127.0.0.1:6380`

Le script vérifie les ports 8010 et 3010 avant de lancer l'application et ne termine aucun processus déjà présent.

## Fonctions principales

Les tâches personnelles restent privées dans `tasks`. Les tâches de groupe vivent dans `project_tasks` et ne sont accessibles qu'aux membres. Les propriétaires peuvent inviter des comptes avec un code aléatoire à durée limitée. Les rôles Owner et Member sont vérifiés par l'API. Notifications et activités sont stockées dans SQLite.

Consultez les guides dans `docs/` pour comprendre le schéma, les permissions, les parcours et l'intégration Redis. Les tests isolés se lancent après installation avec :

```bash
source .venv/bin/activate
pytest -q
```
