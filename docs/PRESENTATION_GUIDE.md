# Préparer la soutenance

## Démonstration à deux comptes

1. Créer le compte A, se connecter et créer un projet.
2. Copier le code qui s'affiche une fois à sa création.
3. Créer le compte B dans une autre session puis rejoindre le projet avec ce code.
4. Revenir sur A et montrer la notification persistante d'adhésion et le rôle Owner/Member.
5. Depuis A, créer une tâche partagée et l'assigner à B.
6. Depuis B, ouvrir Kanban et passer la tâche à « In Progress ».
7. Revenir sur A pour montrer le statut à jour, les notifications et l'activité.
8. Actualiser puis se reconnecter pour démontrer la persistance SQLite.
9. Présenter le tableau de bord et les statistiques de tâches et de projets.

## Questions possibles

- **Pourquoi séparer `tasks` et `project_tasks` ?** Les tâches privées et partagées ont des règles d'accès différentes; deux tables gardent ces règles explicites.
- **Comment un code d'invitation est-il sécurisé ?** Il est aléatoire, expirant, révocable, et seul son hash est conservé. Le texte n'est donné qu'une fois; le propriétaire peut le remplacer.
- **Comment vérifiez-vous qu'un compte est membre ?** Chaque route privée consulte `project_members` côté serveur avant de lire ou modifier.
- **Pourquoi stocker notifications et activités dans SQLite ?** Elles doivent survivre à une déconnexion ou à un redémarrage; Pub/Sub ne conserve pas les messages.
- **Que fait Redis ici ?** Il accélère temporairement des statistiques et diffuse éventuellement un événement, mais SQLite reste la source de vérité.
- **Comment le membre met-il à jour le Kanban ?** Une requête PATCH modifie uniquement le statut si la session appartient au membre assigné; la transaction enregistre aussi activité et notifications.
