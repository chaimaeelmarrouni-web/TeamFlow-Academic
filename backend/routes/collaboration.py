"""Routes REST des espaces, invitations, tâches partagées et notifications."""
import hashlib
import secrets
from contextlib import closing
from fastapi import APIRouter, Depends, HTTPException, Request
from ..database import connect
from ..auth import current_user, require_csrf
from ..models import ProjectInput, JoinProjectInput, SharedTaskInput, SharedTaskStatusInput
from ..collaboration import membership, require_project_role, add_activity, add_notification, invalidate_project_dashboard
from .. import redis_service

router=APIRouter()

def db():
    """Ouvre une connexion SQLite pour une requête collaborative."""
    return connect()

@router.put('/api/projects/{project_id}')
def update_project(project_id:int,data:ProjectInput,user=Depends(require_csrf)):
    """Met à jour les champs du projet si son propriétaire correspond à la session."""
    v=data.model_dump(); v['start_date']=str(v['start_date']) if v['start_date'] else None; v['deadline']=str(v['deadline']) if v['deadline'] else None
    with closing(db()) as conn:
        conn.execute('BEGIN IMMEDIATE')
        try:
            row=conn.execute('SELECT * FROM projects WHERE id=? AND owner_id=?',(project_id,user['id'])).fetchone()
            if not row: raise HTTPException(404,'Projet introuvable')
            conn.execute('UPDATE projects SET name=?,description=?,start_date=?,deadline=?,status=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND owner_id=?',(v['name'],v['description'],v['start_date'],v['deadline'],v['status'],project_id,user['id']))
            add_activity(conn,project_id,user['id'],'project.updated',f"Le projet a été modifié : {v['name']}.")
            invalidate_project_dashboard(conn,project_id)
            row=conn.execute('SELECT * FROM projects WHERE id=? AND owner_id=?',(project_id,user['id'])).fetchone()
            conn.commit()
        except Exception:
            conn.rollback(); raise
    return dict(row)

@router.delete('/api/projects/{project_id}')
def delete_project(project_id:int,user=Depends(require_csrf)):
    """Supprime le projet; SQLite détache ses tâches grâce à ON DELETE SET NULL."""
    with closing(db()) as conn:
        conn.execute('BEGIN IMMEDIATE')
        try:
            project=conn.execute('SELECT name FROM projects WHERE id=? AND owner_id=?',(project_id,user['id'])).fetchone()
            if not project: raise HTTPException(404,'Projet introuvable')
            for member in conn.execute('SELECT user_id FROM project_members WHERE project_id=? AND user_id!=?',(project_id,user['id'])).fetchall():
                add_notification(conn,member['user_id'],'project.deleted',f"Le projet « {project['name']} » a été supprimé.",project_id)
            invalidate_project_dashboard(conn,project_id)
            conn.execute('DELETE FROM projects WHERE id=? AND owner_id=?',(project_id,user['id']))
            conn.commit()
        except Exception:
            conn.rollback(); raise
    redis_service.invalidate(user['id']); return {'deleted':True}

@router.get('/api/projects')
def list_projects(user=Depends(current_user)):
    """Affiche les projets dont le compte est propriétaire ou membre, avec son rôle."""
    with closing(db()) as conn:
        rows=conn.execute('''SELECT p.*,m.role,
            (SELECT COUNT(*) FROM project_tasks t WHERE t.project_id=p.id) total_tasks,
            (SELECT COUNT(*) FROM project_tasks t WHERE t.project_id=p.id AND t.status='Done') completed_tasks
            FROM projects p JOIN project_members m ON m.project_id=p.id
            WHERE m.user_id=? ORDER BY p.updated_at DESC,p.created_at DESC''', (user['id'],)).fetchall()
    result=[]
    for row in rows:
        item=dict(row); item['progress']=round(item['completed_tasks']*100/item['total_tasks']) if item['total_tasks'] else 0; result.append(item)
    return result


@router.get('/api/projects/{project_id}')
def get_project(project_id: int, user=Depends(current_user)):
    """Retourne le détail uniquement aux membres autorisés du projet."""
    with closing(db()) as conn:
        require_project_role(conn,project_id,user['id'])
        project=conn.execute('SELECT p.*,m.role FROM projects p JOIN project_members m ON m.project_id=p.id WHERE p.id=? AND m.user_id=?',(project_id,user['id'])).fetchone()
        tasks=conn.execute("SELECT COUNT(*) total,SUM(status='Done') done FROM project_tasks WHERE project_id=?",(project_id,)).fetchone()
    total=tasks['total']; done=tasks['done'] or 0
    return {**dict(project),'total_tasks':total,'completed_tasks':done,'progress':round(done*100/total) if total else 0}


@router.post('/api/projects/{project_id}/invitations')
def create_invitation(project_id: int, user=Depends(require_csrf)):
    """Remplace le code actif par un nouveau code aléatoire, visible uniquement à sa création."""
    raw_code=secrets.token_urlsafe(24)
    digest=hashlib.sha256(raw_code.encode()).hexdigest()
    with closing(db()) as conn:
        conn.execute('BEGIN IMMEDIATE')
        try:
            require_project_role(conn,project_id,user['id'],('Owner',))
            conn.execute("UPDATE project_invitations SET revoked_at=CURRENT_TIMESTAMP WHERE project_id=? AND revoked_at IS NULL",(project_id,))
            conn.execute('INSERT INTO project_invitations(project_id,code_hash,created_by,expires_at) VALUES(?,?,?,datetime(\'now\',\'+30 days\'))',(project_id,digest,user['id']))
            add_activity(conn,project_id,user['id'],'invitation.created','Un nouveau code d’invitation a été créé.')
            conn.commit()
        except Exception:
            conn.rollback(); raise
    return {'invitation_code':raw_code,'expires_in_days':30,'message':'Copiez ce code maintenant; sa version brute ne sera plus affichée.'}


@router.get('/api/projects/{project_id}/invitations')
def invitation_status(project_id: int, user=Depends(current_user)):
    """Affiche au propriétaire si un code est actif sans révéler son empreinte ou sa valeur."""
    with closing(db()) as conn:
        require_project_role(conn,project_id,user['id'],('Owner',))
        row=conn.execute("SELECT created_at,expires_at FROM project_invitations WHERE project_id=? AND revoked_at IS NULL AND expires_at>datetime('now') ORDER BY id DESC LIMIT 1",(project_id,)).fetchone()
    return {'active':bool(row),'created_at':row['created_at'] if row else None,'expires_at':row['expires_at'] if row else None}


@router.delete('/api/projects/{project_id}/invitations')
def revoke_invitation(project_id: int, user=Depends(require_csrf)):
    """Révoque immédiatement tous les codes actifs de ce projet, réservé au propriétaire."""
    with closing(db()) as conn:
        conn.execute('BEGIN IMMEDIATE')
        try:
            require_project_role(conn,project_id,user['id'],('Owner',))
            conn.execute('UPDATE project_invitations SET revoked_at=CURRENT_TIMESTAMP WHERE project_id=? AND revoked_at IS NULL',(project_id,))
            add_activity(conn,project_id,user['id'],'invitation.revoked','Le code d’invitation a été révoqué.')
            conn.commit()
        except Exception:
            conn.rollback(); raise
    return {'revoked':True}


@router.post('/api/projects/join',status_code=201)
def join_project(data: JoinProjectInput, user=Depends(require_csrf)):
    """Valide un code actif puis ajoute le membre, l'activité et la notification du propriétaire."""
    digest=hashlib.sha256(data.invitation_code.strip().encode()).hexdigest()
    with closing(db()) as conn:
        conn.execute('BEGIN IMMEDIATE')
        try:
            invitation=conn.execute("SELECT i.project_id,p.name,p.owner_id FROM project_invitations i JOIN projects p ON p.id=i.project_id WHERE i.code_hash=? AND i.revoked_at IS NULL AND (i.expires_at IS NULL OR i.expires_at>datetime('now'))",(digest,)).fetchone()
            if not invitation: raise HTTPException(400,'Code invalide, expiré ou révoqué')
            if invitation['owner_id']==user['id'] or membership(conn,invitation['project_id'],user['id']):
                raise HTTPException(409,'Vous êtes déjà membre de ce projet')
            conn.execute("INSERT INTO project_members(project_id,user_id,role) VALUES(?,?,'Member')",(invitation['project_id'],user['id']))
            name=conn.execute('SELECT full_name FROM users WHERE id=?',(user['id'],)).fetchone()['full_name']
            add_activity(conn,invitation['project_id'],user['id'],'member.joined',f'{name} a rejoint le projet.')
            add_notification(conn,invitation['owner_id'],'project.member_joined',f'{name} a rejoint « {invitation["name"]} ». ',invitation['project_id'])
            invalidate_project_dashboard(conn,invitation['project_id'])
            conn.commit()
        except Exception:
            conn.rollback(); raise
    redis_service.publish_event('project.member_joined',project_id=invitation['project_id'])
    return {'project_id':invitation['project_id'],'project_name':invitation['name'],'role':'Member'}


@router.get('/api/projects/{project_id}/members')
def project_members(project_id: int, user=Depends(current_user)):
    """Liste les identités et rôles uniquement aux membres du projet."""
    with closing(db()) as conn:
        require_project_role(conn,project_id,user['id'])
        rows=conn.execute('''SELECT u.id,u.full_name,u.email,m.role,m.joined_at FROM project_members m
            JOIN users u ON u.id=m.user_id WHERE m.project_id=? ORDER BY CASE m.role WHEN 'Owner' THEN 0 ELSE 1 END,u.full_name''',(project_id,)).fetchall()
    return [dict(row) for row in rows]


@router.delete('/api/projects/{project_id}/members/{member_user_id}')
def remove_project_member(project_id: int, member_user_id: int, user=Depends(require_csrf)):
    """Permet au propriétaire seul de retirer un membre et notifie durablement la personne."""
    with closing(db()) as conn:
        conn.execute('BEGIN IMMEDIATE')
        try:
            require_project_role(conn,project_id,user['id'],('Owner',))
            target=membership(conn,project_id,member_user_id)
            if not target or target['role']=='Owner': raise HTTPException(404,'Membre introuvable')
            project=conn.execute('SELECT name FROM projects WHERE id=?',(project_id,)).fetchone()
            add_activity(conn,project_id,user['id'],'member.removed','Un membre a été retiré du projet.')
            add_notification(conn,member_user_id,'project.member_removed',f"Votre accès à « {project['name']} » a été retiré.",project_id)
            redis_service.invalidate(member_user_id)
            conn.execute('DELETE FROM project_members WHERE project_id=? AND user_id=?',(project_id,member_user_id))
            invalidate_project_dashboard(conn,project_id)
            conn.commit()
        except Exception:
            conn.rollback(); raise
    return {'removed':True}


@router.get('/api/projects/{project_id}/tasks')
def list_shared_tasks(project_id: int, request: Request, user=Depends(current_user)):
    """Liste les tâches collaboratives d'un projet pour ses membres et applique des filtres."""
    with closing(db()) as conn:
        require_project_role(conn,project_id,user['id'])
        clauses=['t.project_id=?']; values=[project_id]
        for key,column in [('status','status'),('priority','priority'),('assignee','assigned_user_id')]:
            value=request.query_params.get(key)
            if value:
                if key=='assignee':
                    try: value=int(value)
                    except ValueError: raise HTTPException(422,'Identifiant de membre invalide')
                clauses.append(f't.{column}=?'); values.append(value)
        rows=conn.execute('''SELECT t.*,creator.full_name creator_name,assignee.full_name assignee_name
            FROM project_tasks t JOIN users creator ON creator.id=t.creator_id
            LEFT JOIN users assignee ON assignee.id=t.assigned_user_id WHERE '''+' AND '.join(clauses)+' ORDER BY t.deadline IS NULL,t.deadline,t.created_at DESC',values).fetchall()
    return [dict(row) for row in rows]


@router.post('/api/projects/{project_id}/tasks',status_code=201)
def create_shared_task(project_id: int, data: SharedTaskInput, user=Depends(require_csrf)):
    """Crée une tâche du projet, vérifie l'assigné, puis enregistre activité et notifications."""
    values=data.model_dump(); values['deadline']=str(values['deadline']) if values['deadline'] else None
    with closing(db()) as conn:
        conn.execute('BEGIN IMMEDIATE')
        try:
            require_project_role(conn,project_id,user['id'],('Owner',))
            project=conn.execute('SELECT name FROM projects WHERE id=?',(project_id,)).fetchone()
            if values['assigned_user_id'] is not None and not membership(conn,project_id,values['assigned_user_id']): raise HTTPException(400,'La personne assignée doit être membre du projet')
            cur=conn.execute('''INSERT INTO project_tasks(project_id,creator_id,assigned_user_id,title,description,priority,status,deadline)
                VALUES(?,?,?,?,?,?,?,?)''',(project_id,user['id'],values['assigned_user_id'],values['title'],values['description'],values['priority'],values['status'],values['deadline']))
            task_id=cur.lastrowid
            add_activity(conn,project_id,user['id'],'task.created',f"La tâche « {values['title']} » a été créée.",task_id)
            for row in conn.execute('SELECT user_id FROM project_members WHERE project_id=? AND user_id!=?',(project_id,user['id'])).fetchall():
                add_notification(conn,row['user_id'],'task.created',f"Nouvelle tâche dans « {project['name']} » : {values['title']}.",project_id,task_id)
            if values['assigned_user_id'] is not None:
                add_notification(conn,values['assigned_user_id'],'task.assigned',f"La tâche « {values['title']} » vous a été assignée dans le projet « {project['name']} ».",project_id,task_id)
                add_activity(conn,project_id,user['id'],'task.assigned',f"La tâche « {values['title']} » a été assignée.",task_id)
            invalidate_project_dashboard(conn,project_id)
            result=conn.execute('SELECT * FROM project_tasks WHERE id=?',(task_id,)).fetchone()
            conn.commit()
        except Exception:
            conn.rollback(); raise
    redis_service.publish_task_event('task.created',task_id)
    return dict(result)


@router.put('/api/projects/{project_id}/tasks/{task_id}')
def update_shared_task(project_id: int, task_id: int, data: SharedTaskInput, user=Depends(require_csrf)):
    """Modifie les détails d'une tâche partagée; cette action complète est réservée au Owner."""
    v=data.model_dump(); v['deadline']=str(v['deadline']) if v['deadline'] else None
    with closing(db()) as conn:
        conn.execute('BEGIN IMMEDIATE')
        try:
            require_project_role(conn,project_id,user['id'],('Owner',))
            old=conn.execute('SELECT * FROM project_tasks WHERE id=? AND project_id=?',(task_id,project_id)).fetchone()
            if not old: raise HTTPException(404,'Tâche introuvable')
            project=conn.execute('SELECT name FROM projects WHERE id=?',(project_id,)).fetchone()
            if v['assigned_user_id'] is not None and not membership(conn,project_id,v['assigned_user_id']): raise HTTPException(400,'La personne assignée doit être membre du projet')
            conn.execute('''UPDATE project_tasks SET title=?,description=?,assigned_user_id=?,priority=?,status=?,deadline=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND project_id=?''',(v['title'],v['description'],v['assigned_user_id'],v['priority'],v['status'],v['deadline'],task_id,project_id))
            if old['assigned_user_id']!=v['assigned_user_id'] and v['assigned_user_id'] is not None:
                add_notification(conn,v['assigned_user_id'],'task.assigned',f"La tâche « {v['title']} » vous a été assignée dans le projet « {project['name']} ».",project_id,task_id)
                add_activity(conn,project_id,user['id'],'task.assigned',f"La tâche « {v['title']} » a été assignée.",task_id)
            if old['status']!=v['status']:
                add_activity(conn,project_id,user['id'],'task.status_changed',f"« {v['title']} » est passée à {v['status']}.",task_id)
                for row in conn.execute('SELECT user_id FROM project_members WHERE project_id=? AND user_id!=?',(project_id,user['id'])).fetchall():
                    add_notification(conn,row['user_id'],'task.status_changed',f"Statut modifié : {v['title']} → {v['status']}.",project_id,task_id)
            invalidate_project_dashboard(conn,project_id)
            result=conn.execute('SELECT * FROM project_tasks WHERE id=?',(task_id,)).fetchone()
            conn.commit()
        except Exception:
            conn.rollback(); raise
    redis_service.publish_task_event('task.updated',task_id)
    return dict(result)


@router.patch('/api/projects/{project_id}/tasks/{task_id}/status')
def update_assigned_task_status(project_id: int, task_id: int, data: SharedTaskStatusInput, user=Depends(require_csrf)):
    """Autorise un membre à changer uniquement le statut d'une tâche qui lui est assignée."""
    with closing(db()) as conn:
        conn.execute('BEGIN IMMEDIATE')
        try:
            role=require_project_role(conn,project_id,user['id'])
            task=conn.execute('SELECT * FROM project_tasks WHERE id=? AND project_id=?',(task_id,project_id)).fetchone()
            if not task: raise HTTPException(404,'Tâche introuvable')
            if role!='Owner' and task['assigned_user_id']!=user['id']: raise HTTPException(403,'Cette tâche ne vous est pas assignée')
            if task['status']!=data.status:
                conn.execute('UPDATE project_tasks SET status=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',(data.status,task_id))
                add_activity(conn,project_id,user['id'],'task.status_changed',f"« {task['title']} » est passée à {data.status}.",task_id)
                for row in conn.execute('SELECT user_id FROM project_members WHERE project_id=? AND user_id!=?',(project_id,user['id'])).fetchall():
                    add_notification(conn,row['user_id'],'task.status_changed',f"Statut modifié : {task['title']} → {data.status}.",project_id,task_id)
            invalidate_project_dashboard(conn,project_id)
            result=conn.execute('SELECT * FROM project_tasks WHERE id=?',(task_id,)).fetchone()
            conn.commit()
        except Exception:
            conn.rollback(); raise
    redis_service.publish_task_event('task.status_changed',task_id)
    return dict(result)


@router.delete('/api/projects/{project_id}/tasks/{task_id}')
def delete_shared_task(project_id: int, task_id: int, user=Depends(require_csrf)):
    """Supprime une tâche partagée et enregistre l'action dans le fil d'activité."""
    with closing(db()) as conn:
        conn.execute('BEGIN IMMEDIATE')
        try:
            require_project_role(conn,project_id,user['id'],('Owner',))
            task=conn.execute('SELECT title FROM project_tasks WHERE id=? AND project_id=?',(task_id,project_id)).fetchone()
            if not task: raise HTTPException(404,'Tâche introuvable')
            add_activity(conn,project_id,user['id'],'task.deleted',f"La tâche « {task['title']} » a été supprimée.",task_id)
            conn.execute('DELETE FROM project_tasks WHERE id=?',(task_id,))
            invalidate_project_dashboard(conn,project_id)
            conn.commit()
        except Exception:
            conn.rollback(); raise
    return {'deleted':True}


@router.get('/api/projects/{project_id}/activities')
def project_activities(project_id: int, user=Depends(current_user)):
    """Retourne les événements persistants récents accessibles aux membres du projet."""
    with closing(db()) as conn:
        require_project_role(conn,project_id,user['id'])
        rows=conn.execute('''SELECT a.*,u.full_name actor_name FROM project_activities a
            LEFT JOIN users u ON u.id=a.actor_user_id WHERE a.project_id=? ORDER BY a.id DESC LIMIT 100''',(project_id,)).fetchall()
    return [dict(row) for row in rows]


@router.get('/api/notifications')
def list_notifications(unread_only: bool = False, user=Depends(current_user)):
    """Liste uniquement les notifications du compte connecté, avec liens de contexte."""
    query='SELECT * FROM notifications WHERE recipient_user_id=?'
    if unread_only: query+=' AND is_read=0'
    query+=' ORDER BY id DESC LIMIT 100'
    with closing(db()) as conn: rows=conn.execute(query,(user['id'],)).fetchall()
    return [dict(row) for row in rows]


@router.get('/api/notifications/unread-count')
def unread_notification_count(user=Depends(current_user)):
    """Compte côté serveur les notifications non lues de la personne connectée."""
    with closing(db()) as conn: count=conn.execute('SELECT COUNT(*) FROM notifications WHERE recipient_user_id=? AND is_read=0',(user['id'],)).fetchone()[0]
    return {'unread_count':count}


@router.patch('/api/notifications/{notification_id}/read')
def read_notification(notification_id: int, user=Depends(require_csrf)):
    """Marque comme lue uniquement une notification appartenant à cet utilisateur."""
    with closing(db()) as conn: cur=conn.execute('UPDATE notifications SET is_read=1 WHERE id=? AND recipient_user_id=?',(notification_id,user['id']))
    if not cur.rowcount: raise HTTPException(404,'Notification introuvable')
    return {'read':True}


@router.patch('/api/notifications/read-all')
def read_all_notifications(user=Depends(require_csrf)):
    """Marque comme lues toutes les notifications du seul compte connecté."""
    with closing(db()) as conn: conn.execute('UPDATE notifications SET is_read=1 WHERE recipient_user_id=?',(user['id'],))
    return {'read_all':True}

