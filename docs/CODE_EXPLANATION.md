# Explication du code

## Une tâche personnelle

`frontend/js/tasks.js` lit le formulaire puis appelle `api.send`. `frontend/js/api.js` transforme les champs en JSON, envoie `fetch` vers `http://127.0.0.1:8010` et joint les cookies de session et le jeton CSRF. FastAPI choisit `create_task`, Pydantic valide `TaskInput`, `current_user` détermine le compte depuis la session et une requête SQL paramétrée écrit dans `tasks`. La réponse JSON permet ensuite à JavaScript de rafraîchir le DOM.

## Collaboration

`backend/routes/collaboration.py` vérifie l'appartenance au projet avant chaque lecture. Pour une mutation, la route démarre `BEGIN IMMEDIATE`, fait ses changements SQLite, ajoute notifications/activités et valide avec `commit`; une erreur annule le groupe avec `rollback`. Le client ne choisit jamais le rôle Owner. Le serveur le lit dans `project_members`.

Un projet crée automatiquement son entrée Owner et un code d'invitation cryptographiquement aléatoire. Seule l'empreinte SHA-256 du code est stockée; la valeur brute apparaît lors de la création ou d'une régénération, puis ne peut être relue. Le code expire après 30 jours et chaque nouvelle génération révoque l'ancien.

Les tâches d'équipe sont enregistrées dans `project_tasks`, séparées des tâches personnelles. Un Owner crée ou modifie les détails et choisit un responsable qui doit appartenir à l'équipe. Un Member ne peut changer que le statut d'une tâche qui lui est assignée. Le changement écrit l'état, l'activité et les notifications dans une transaction.

## Notifications et activité

`notifications` stocke le destinataire, le type, le texte, la date et l'état lu. Les routes filtrent toujours par le compte authentifié. Le frontend demande le compteur, affiche le panneau et actualise la liste périodiquement. `project_activities` garde les événements pertinents visibles aux membres du projet.

## Redis

`redis_service.cached` cherche d'abord le résultat de dashboard dans Redis. Un MISS charge SQLite puis écrit avec TTL 60 secondes; un HIT rend le JSON déjà présent. Les changements collaboratifs invalident la clé de chaque membre. Si Redis est absent, SQLite répond toujours. Pub/Sub diffuse un événement facultatif, tandis que la notification persistante a déjà été enregistrée dans SQLite.
