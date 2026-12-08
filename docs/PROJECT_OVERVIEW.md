# Présentation du projet

TeamFlow-Academic organise les études et les projets d'équipe. Un étudiant peut conserver des tâches personnelles privées et collaborer avec d'autres comptes dans des espaces de projet.

## Utilisateurs et fonctions

Chaque compte s'inscrit et possède une session serveur. Le créateur d'un projet en est Owner et peut inviter d'autres comptes via un code à usage partagé, révocable et expirant après 30 jours. Les membres voient les tâches communes, le Kanban, les personnes et le fil d'activité. Les notifications personnelles restent disponibles après déconnexion.

## Architecture

- `frontend/` : écran de connexion, vues Dashboard, tâches, projets, Kanban et notifications en HTML/CSS/JavaScript Vanilla.
- `backend/main.py` : démarrage FastAPI, compte, tâches personnelles, dashboard et Redis.
- `backend/routes/collaboration.py` : routes et transactions de projets, invitations, membres, tâches communes et notifications.
- `backend/auth.py` : validation de session et jeton CSRF.
- `backend/collaboration.py` : règles d'appartenance, rôles, activités et invalidation du cache.
- `backend/database.py` : connexions SQLite, clés étrangères et migrations additives.
- `backend/models.py` : validation des corps JSON avec Pydantic.
- `backend/redis_service.py` : cache Dashboard, publication Pub/Sub et diagnostic de connexion.
- `tests/` : tests API avec comptes et bases isolés.

## Séparation des données

`tasks` conserve les tâches personnelles. `project_tasks` contient les tâches partagées avec leur créateur, leur responsable, statut et priorité. Cette séparation rend les règles d'accès plus simples à vérifier. SQLite est la source de vérité pour comptes, projets, tâches, activités et notifications; Redis reste facultatif.
