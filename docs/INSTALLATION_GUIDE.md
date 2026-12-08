# Installation et configuration multiplateforme

## Prérequis

Sur macOS et Windows 10/11, installez Git et Python 3.10 ou plus récent. Windows 10/11 dispose de Windows PowerShell ; installez Python 3.10+ avec le lanceur `py`. Le premier démarrage requiert une connexion Internet pour installer les paquets listés dans `requirements.txt`.

Le lanceur macOS est `start.sh` et requiert Bash ainsi que `lsof`. Le lanceur Windows est `start.ps1` et utilise Windows PowerShell ou PowerShell ainsi que `Get-NetTCPConnection`. Redis n'est pas requis.

## macOS

Dans Terminal, remplacez le dossier courant par la copie clonée :

```bash
git clone https://github.com/chaimaeelmarrouni-web/TeamFlow-Academic.git
cd TeamFlow-Academic
cp .env.example .env
./start.sh
```

`start.sh` crée `.venv` si nécessaire, installe les paquets depuis `requirements.txt`, vérifie les ports et démarre le frontend et FastAPI. Arrêtez-le avec Ctrl+C.

## Windows 10/11

Dans Windows PowerShell :

```powershell
git clone https://github.com/chaimaeelmarrouni-web/TeamFlow-Academic.git
Set-Location TeamFlow-Academic
Copy-Item .env.example .env
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
```

`start.ps1` accepte le lanceur `py -3` ou `python.exe`, vérifie Python 3.10+, crée `.venv` si nécessaire et installe `requirements.txt`. Il vérifie que les ports 8010 et 3010 sont libres, puis lance le serveur HTTP Python et Uvicorn sur `127.0.0.1`. Si l'un des ports est occupé, il s'arrête sans tuer de processus. Avec Ctrl+C, il ne termine que les processus qu'il a démarrés.

`-ExecutionPolicy Bypass` ne s'applique qu'au processus PowerShell lancé par cette commande ; aucune politique permanente n'est changée. Si l'exécution est autorisée par votre configuration, vous pouvez aussi lancer `.\start.ps1` directement.

## Fichier .env et SQLite

Chaque membre crée son `.env` local à partir de `.env.example`. Le script le copie automatiquement si le fichier n'existe pas. N'ajoutez jamais ce fichier personnel au dépôt.

La configuration fixe `API_HOST=127.0.0.1`, `API_PORT=8010`, `FRONTEND_PORT=3010`, Redis sur `6380` et `DATABASE_PATH=data/teamflow_academic.db`. La notation `/` du chemin SQLite fonctionne avec `pathlib` sur les deux systèmes. Au démarrage de FastAPI, le cycle ASGI appelle `initialize_database()`, qui crée les tables absentes via `CREATE TABLE IF NOT EXISTS`. La base est locale à chaque clone ; le démarrage ne la réinitialise pas et aucun fichier SQLite n'est versionné.

## Adresses locales

- Interface : http://127.0.0.1:3010
- API FastAPI : http://127.0.0.1:8010
- Documentation Swagger : http://127.0.0.1:8010/docs
- Redis facultatif : `redis://127.0.0.1:6380/0`

## Redis facultatif

Redis peut rester non installé et non démarré : authentification, tâches, projets et notifications restent disponibles avec SQLite. Pour tester le cache et Pub/Sub, installez un serveur Redis adapté à votre système et lancez-le sur le port 6380. Sur les systèmes où `redis-server` est disponible :

```text
redis-server --port 6380
```

L'application ne démarre pas Redis elle-même. Conservez `REDIS_URL=redis://127.0.0.1:6380/0` dans le `.env` local.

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

Les tests utilisent des bases temporaires dans `tests/`; ils ne doivent pas réinitialiser `data/teamflow_academic.db`.

## Dépannage

- **Port occupé** : libérez manuellement 8010 ou 3010 après avoir identifié le processus ; les scripts ne l'arrêtent pas.
- **Redis indisponible** : vérifiez le serveur sur 6380 et `REDIS_URL` ; les fonctionnalités principales continuent avec SQLite.
- **Dépendances** : relancez le script correspondant ; il installe les paquets déclarés dans `requirements.txt`.
