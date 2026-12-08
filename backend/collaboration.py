"""Règles partagées de membres, rôles, activités et cache de projet."""
from . import redis_service


def membership(conn, project_id: int, user_id: int):
    """Retourne le rôle d'un membre ou None si la personne n'appartient pas au projet."""
    return conn.execute('SELECT role FROM project_members WHERE project_id=? AND user_id=?',(project_id,user_id)).fetchone()


def require_project_role(conn, project_id: int, user_id: int, roles=('Owner','Member')):
    """Vérifie l'appartenance et le rôle avant de laisser consulter ou modifier le projet."""
    member=membership(conn,project_id,user_id)
    if not member or member['role'] not in roles:
        from fastapi import HTTPException
        raise HTTPException(404,'Projet introuvable')
    return member['role']


def add_activity(conn, project_id: int, actor_id: int | None, action: str, message: str, task_id: int | None=None):
    """Enregistre une action réelle dans le journal persistant du projet."""
    conn.execute('INSERT INTO project_activities(project_id,actor_user_id,action_type,task_id,message) VALUES(?,?,?,?,?)',(project_id,actor_id,action,task_id,message))


def add_notification(conn, recipient_id: int, kind: str, message: str, project_id: int | None=None, task_id: int | None=None):
    """Insère une notification durable liée à son destinataire et à son contexte."""
    conn.execute('INSERT INTO notifications(recipient_user_id,project_id,task_id,type,message) VALUES(?,?,?,?,?)',(recipient_id,project_id,task_id,kind,message))


def invalidate_project_dashboard(conn, project_id: int):
    """Supprime le cache dashboard de chaque membre affecté par le changement."""
    for row in conn.execute('SELECT user_id FROM project_members WHERE project_id=?',(project_id,)).fetchall():
        redis_service.invalidate(row['user_id'])
