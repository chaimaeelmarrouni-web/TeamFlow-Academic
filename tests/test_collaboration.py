"""Parcours d'équipe à deux comptes et vérifications d'autorisation côté API."""
from tests.test_auth import register

PASSWORD='MotDePasseSecurise123'


def sign_in(client,email):
    """Ouvre une session et renvoie l'en-tête CSRF de ce compte."""
    response=client.post('/api/auth/login',json={'email':email,'password':PASSWORD})
    assert response.status_code==200
    return {'X-CSRF-Token':client.cookies.get('tfa_csrf')}


def test_owner_invitation_member_task_notifications_and_activity(client):
    """Vérifie persistance, tâches séparées et permissions de deux comptes réels."""
    register(client,'owner@example.edu')
    owner_csrf=sign_in(client,'owner@example.edu')
    created=client.post('/api/projects',headers=owner_csrf,json={'name':'Projet robotique','description':'Travail de groupe'})
    assert created.status_code==201
    assert len(created.json()['invitation_code'])>=24
    project_id=created.json()['id']
    assert client.get('/api/projects').json()[0]['role']=='Owner'
    code_response=client.post(f'/api/projects/{project_id}/invitations',headers=owner_csrf)
    assert code_response.status_code==200
    code=code_response.json()['invitation_code']
    assert client.get(f'/api/projects/{project_id}/invitations').json()['active'] is True

    register(client,'member@example.edu')
    member_csrf=sign_in(client,'member@example.edu')
    assert client.post('/api/projects/join',headers=member_csrf,json={'invitation_code':'invalid-code-123'}).status_code==400
    joined=client.post('/api/projects/join',headers=member_csrf,json={'invitation_code':code})
    assert joined.status_code==201 and joined.json()['role']=='Member'
    assert client.post('/api/projects/join',headers=member_csrf,json={'invitation_code':code}).status_code==409
    members=client.get(f'/api/projects/{project_id}/members').json()
    member=next(person for person in members if person['email']=='member@example.edu')
    assert member['role']=='Member'
    # Le propriétaire est la seule personne autorisée à créer les tâches partagées.
    assert client.post(f'/api/projects/{project_id}/tasks',headers=member_csrf,json={'title':'Non autorisé'}).status_code==404
    assert client.get(f'/api/projects/{project_id}').status_code==200
    assert client.get('/api/notifications/unread-count').json()['unread_count']==0

    # Le changement de compte crée une autre session serveur, comme dans deux navigateurs séparés.
    owner_csrf=sign_in(client,'owner@example.edu')
    assert client.get('/api/notifications/unread-count').json()['unread_count']==1
    notice=client.get('/api/notifications').json()[0]
    assert notice['type']=='project.member_joined' and notice['is_read']==0
    owner_notice_id=notice['id']
    register(client,'outsider@example.edu')
    outsider_csrf=sign_in(client,'outsider@example.edu')
    assert client.patch(f'/api/notifications/{owner_notice_id}/read',headers=outsider_csrf).status_code==404
    owner_csrf=sign_in(client,'owner@example.edu')
    assert client.patch(f"/api/notifications/{notice['id']}/read",headers=owner_csrf).status_code==200
    assert client.get('/api/notifications/unread-count').json()['unread_count']==0

    assert client.get('/api/dashboard/stats').json()['total_projects']==1
    invalid_assignee=client.post(f'/api/projects/{project_id}/tasks',headers=owner_csrf,json={'title':'Invalid','assigned_user_id':9999})
    assert invalid_assignee.status_code==400
    task_response=client.post(f'/api/projects/{project_id}/tasks',headers=owner_csrf,json={
        'title':'Construire le prototype','assigned_user_id':member['id'],'priority':'High','deadline':'2030-05-20'
    })
    assert task_response.status_code==201
    task_id=task_response.json()['id']
    assert task_response.json()['assigned_user_id']==member['id']
    task_list=client.get(f'/api/projects/{project_id}/tasks').json()
    assert task_list[0]['id']==task_id and task_list[0]['assignee_name']
    # Une tâche de groupe ne se glisse pas dans la liste des tâches personnelles.
    assert client.get('/api/tasks').json()==[]

    member_csrf=sign_in(client,'member@example.edu')
    assert client.get(f'/api/projects/{project_id}/tasks').json()[0]['id']==task_id
    assert client.get('/api/notifications/unread-count').json()['unread_count']==2
    assigned_notice=next(item for item in client.get('/api/notifications').json() if item['type']=='task.assigned')
    assert assigned_notice['project_id']==project_id and assigned_notice['task_id']==task_id
    assert 'Construire le prototype' in assigned_notice['message'] and 'Projet robotique' in assigned_notice['message']
    # La notification reste stockée après une déconnexion et une nouvelle connexion.
    assert client.post('/api/auth/logout',headers=member_csrf).status_code==200
    member_csrf=sign_in(client,'member@example.edu')
    assert any(item['id']==assigned_notice['id'] for item in client.get('/api/notifications').json())
    assert client.patch(f'/api/projects/{project_id}/tasks/{task_id}/status',headers=member_csrf,json={'status':'In Progress'}).status_code==200
    # Un membre ne peut modifier les champs réservés au propriétaire.
    assert client.put(f'/api/projects/{project_id}/tasks/{task_id}',headers=member_csrf,json={'title':'Vol','status':'Done'}).status_code==404
    assert client.delete(f'/api/projects/{project_id}/invitations',headers=member_csrf).status_code==404

    owner_csrf=sign_in(client,'owner@example.edu')
    assert client.get(f'/api/projects/{project_id}/tasks').json()[0]['status']=='In Progress'
    assert client.get('/api/notifications/unread-count').json()['unread_count']==1
    activities=client.get(f'/api/projects/{project_id}/activities').json()
    assert {entry['action_type'] for entry in activities}>={'project.created','invitation.created','member.joined','task.created','task.assigned','task.status_changed'}
    # Persistance après déconnexion/reconnexion et isolation d'une tâche privée.
    assert client.post('/api/auth/logout',headers=owner_csrf).status_code==200
    owner_csrf=sign_in(client,'owner@example.edu')
    private=client.post('/api/tasks',headers=owner_csrf,json={'title':'Notes personnelles'})
    assert private.status_code==201
    sign_in(client,'member@example.edu')
    assert client.get('/api/tasks').json()==[]
    assert client.get(f'/api/projects/{project_id}').status_code==200
    assert client.get(f'/api/projects/{project_id}/activities').status_code==200
    # Un membre non assigné ne peut pas déplacer la tâche dans le Kanban.
    outsider_csrf=sign_in(client,'outsider@example.edu')
    assert client.post('/api/projects/join',headers=outsider_csrf,json={'invitation_code':code}).status_code==201
    assert client.patch(f'/api/projects/{project_id}/tasks/{task_id}/status',headers=outsider_csrf,json={'status':'Done'}).status_code==403
    owner_csrf=sign_in(client,'owner@example.edu')
    assert client.delete(f'/api/projects/{project_id}/members/{member["id"]}',headers=owner_csrf).status_code==200
    member_csrf=sign_in(client,'member@example.edu')
    assert client.get(f'/api/projects/{project_id}').status_code==404
    assert client.get('/api/notifications').json()[0]['type']=='project.member_removed'


def test_private_project_revoked_invitation_and_member_notification_isolation(client):
    """Vérifie projet privé, révocation immédiate et isolation des notifications."""
    register(client,'owner@example.edu'); owner_headers=sign_in(client,'owner@example.edu')
    project=client.post('/api/projects',headers=owner_headers,json={'name':'Secret'}).json()
    code=client.post(f"/api/projects/{project['id']}/invitations",headers=owner_headers).json()['invitation_code']
    register(client,'outsider@example.edu'); outsider_headers=sign_in(client,'outsider@example.edu')
    assert client.get(f"/api/projects/{project['id']}").status_code==404
    assert client.post(f"/api/projects/{project['id']}/invitations",headers=outsider_headers).status_code==404
    owner_headers=sign_in(client,'owner@example.edu')
    assert client.delete(f"/api/projects/{project['id']}/invitations",headers=owner_headers).status_code==200
    outsider_headers=sign_in(client,'outsider@example.edu')
    assert client.post('/api/projects/join',headers=outsider_headers,json={'invitation_code':code}).status_code==400
    assert client.get('/api/notifications').json()==[]


def test_invitation_expiration_and_replacement(client):
    """Un code arrivé à expiration échoue et le propriétaire peut le remplacer."""
    import hashlib
    from backend.database import connect
    register(client,'owner@example.edu'); owner_headers=sign_in(client,'owner@example.edu')
    project=client.post('/api/projects',headers=owner_headers,json={'name':'Équipe expirante'}).json()
    old_code=project['invitation_code']
    old_hash=hashlib.sha256(old_code.encode()).hexdigest()
    with connect() as conn:
        conn.execute("UPDATE project_invitations SET expires_at='2000-01-01 00:00:00' WHERE code_hash=?",(old_hash,))
    register(client,'member@example.edu'); member_headers=sign_in(client,'member@example.edu')
    assert client.post('/api/projects/join',headers=member_headers,json={'invitation_code':old_code}).status_code==400
    owner_headers=sign_in(client,'owner@example.edu')
    replacement=client.post(f"/api/projects/{project['id']}/invitations",headers=owner_headers).json()['invitation_code']
    member_headers=sign_in(client,'member@example.edu')
    assert client.post('/api/projects/join',headers=member_headers,json={'invitation_code':replacement}).status_code==201
    assert client.post('/api/projects/join',headers=member_headers,json={'invitation_code':old_code}).status_code==400
