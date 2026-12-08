# Redis côté backend

SQLite conserve durablement les utilisateurs, projets, tâches, notifications et activités. Redis est un complément facultatif utilisé par le backend pour mettre en cache des statistiques et diffuser des événements. Il n’est pas présenté dans l’interface utilisateur.

## Cache du Dashboard

La route `GET /api/dashboard/stats` calcule les statistiques depuis SQLite via sa fonction de chargement, puis le service Redis les met en cache sous une clé propre à l’utilisateur (`tfa:dashboard:{id}`). Un résultat est gardé 60 secondes (`SET` avec `EX`). Si Redis est absent ou échoue, le backend renvoie les statistiques calculées depuis SQLite. Les opérations concernées invalident les clés des utilisateurs affectés. Les informations HIT/MISS restent des métadonnées de réponse API et ne sont pas affichées dans l’interface.

## Pub/Sub

Après les mutations persistées dans SQLite, le backend peut publier des événements applicatifs sur `tfa:task-events`. Le processus optionnel `python -m backend.redis_subscriber` doit être lancé séparément pour recevoir et afficher ces messages. Pub/Sub ne conserve pas les messages pour les abonnés absents. Les notifications visibles aux utilisateurs restent persistées dans SQLite et ne dépendent pas de Pub/Sub.

## Configuration et diagnostic

`REDIS_URL` configure le client `redis-py`; la valeur locale de référence est `redis://127.0.0.1:6380/0`. La route authentifiée `GET /api/redis/status` est réservée au diagnostic technique. Les routes de démonstration du Redis Lab ne font plus partie de l’API.
