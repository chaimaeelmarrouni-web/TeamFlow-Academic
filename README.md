# TeamFlow-Academic

Plateforme pédagogique de gestion d'études et de collaboration en équipe. Le navigateur utilise HTML/CSS/JavaScript Vanilla, l'API FastAPI valide les échanges, SQLite conserve les données et Redis peut accélérer le tableau de bord ou diffuser des événements.

## Prérequis communs

- Git pour cloner le dépôt.
- Python 3.10 ou plus récent.
- Une connexion Internet lors du premier lancement pour installer les dépendances Python.
- Redis est facultatif : les fonctions principales restent disponibles sans serveur Redis.

## macOS

Le lanceur macOS requiert Bash et `lsof` pour vérifier les ports. Depuis Terminal :

```bash
git clone https://github.com/chaimaeelmarrouni-web/TeamFlow-Academic.git
cd TeamFlow-Academic
cp .env.example .env
./start.sh
```

`start.sh` crée `.venv` si nécessaire, installe `requirements.txt` et démarre le frontend ainsi que FastAPI.

## Windows 10/11

Installez Python 3.10+ (avec le lanceur `py`) et Git. Le script PowerShell lit le `.env`, crée `.venv` si nécessaire, installe les dépendances et démarre les deux serveurs :

```powershell
git clone https://github.com/chaimaeelmarrouni-web/TeamFlow-Academic.git
Set-Location TeamFlow-Academic
Copy-Item .env.example .env
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
```

La politique d'exécution est contournée uniquement pour ce processus PowerShell ; aucun réglage système n'est modifié. Arrêtez l'application avec Ctrl+C. Le script ne termine que ses propres processus.

## Configuration locale et base SQLite

Chaque membre crée son propre `.env` depuis `.env.example`; `.env` n'est pas versionné. Le script le crée aussi automatiquement s'il est absent. Le modèle contient les ports fixes, `REDIS_URL`, `COOKIE_SECURE` et `DATABASE_PATH` sans identifiants réels.

À la première exécution, FastAPI appelle `initialize_database()` et crée les tables absentes dans `data/teamflow_academic.db`. La base locale n'est pas partagée par Git et n'est ni supprimée ni réinitialisée par les scripts de démarrage. Chaque membre crée son propre compte depuis l'application.

## Adresses et ports

- Frontend : http://127.0.0.1:3010
- API FastAPI : http://127.0.0.1:8010
- Documentation technique : http://127.0.0.1:8010/docs
- Redis facultatif : `redis://127.0.0.1:6380/0`

Les ports 8010 et 3010 sont vérifiés avant le lancement. En cas de conflit, le script s'arrête sans arrêter le processus qui utilise déjà le port.

## Redis facultatif

L'application reste utilisable sans installer ni démarrer Redis ; SQLite demeure la source permanente des données. Pour tester le cache et Pub/Sub, installez un serveur Redis séparément et lancez-le sur le port 6380. Sur les systèmes fournissant `redis-server`, la commande est :

```text
redis-server --port 6380
```

Gardez le serveur Redis dans son propre terminal. Le backend utilise alors `REDIS_URL=redis://127.0.0.1:6380/0`.

## Tests

macOS :

```bash
source .venv/bin/activate
pytest -q
```

Windows PowerShell :

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Consultez `docs/` pour le schéma, les permissions, la collaboration et l'intégration Redis.
