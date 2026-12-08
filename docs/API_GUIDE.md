# Guide API

Une API REST permet au navigateur d'appeler le backend avec HTTP et JSON. GET lit, POST crée ou déclenche une action, PUT remplace les champs d'une ressource, PATCH met à jour une partie, DELETE supprime. FastAPI expose `/docs` pour essayer les routes.

Les routes d'écriture exigent une session et l'en-tête `X-CSRF-Token`. L'identité et le rôle viennent de la session et de SQLite, jamais d'un `user_id` déclaré par le navigateur.

| Route | Rôle et accès |
|---|---|
| `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`, `POST /api/auth/logout` | Compte et session |
| `GET/POST /api/tasks`, `GET/PUT/DELETE /api/tasks/{id}` | Tâches personnelles privées |
| `GET/POST /api/projects` | Projets visibles aux membres; création Owner |
| `GET/PUT/DELETE /api/projects/{id}` | Détail membre; édition et suppression Owner |
| `POST /api/projects/{id}/invitations`, `GET .../invitations`, `DELETE .../invitations` | Créer/renouveler, consulter l'état et révoquer (Owner); le code brut s'affiche une fois |
| `POST /api/projects/join` | Rejoindre par code (compte déjà connecté) |
| `GET /api/projects/{id}/members`, `DELETE .../members/{user_id}` | Membres; retrait Owner |
| `GET/POST /api/projects/{id}/tasks` | Lister et créer les tâches de groupe (création Owner) |
| `PUT /api/projects/{id}/tasks/{task_id}`, `PATCH .../{task_id}/status`, `DELETE .../{task_id}` | Détails Owner; statut par Owner ou responsable membre; suppression Owner |
| `GET /api/projects/{id}/activities` | Fil réel du projet, membres seulement |
| `GET /api/notifications`, `GET /api/notifications/unread-count` | Notifications du compte connecté |
| `PATCH /api/notifications/{id}/read`, `PATCH /api/notifications/read-all` | Marquer ses propres notifications |
| `GET /api/dashboard/stats`, `GET /api/health` | Statistiques authentifiées et santé du serveur |
| `GET /api/redis/status` | Diagnostic technique Redis, session requise |

Une erreur 401 indique une session absente, 403 une action interdite ou un jeton CSRF invalide, 404 une ressource privée ou absente, 409 une adhésion en doublon et 422 des champs invalides.
