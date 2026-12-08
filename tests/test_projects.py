"""Tests des projets et du calcul de progression à partir des tâches partagées."""
from tests.test_auth import register


def test_project_progression_and_crud(client):
    register(client); client.post('/api/auth/login',json={'email':'a@example.edu','password':'MotDePasseSecurise123'}); headers={'X-CSRF-Token':client.cookies.get('tfa_csrf')}
    p=client.post('/api/projects',headers=headers,json={'name':'Projet IA'}); assert p.status_code==201; pid=p.json()['id']
    assert client.get('/api/projects').json()[0]['progress']==0
    a=client.post(f'/api/projects/{pid}/tasks',headers=headers,json={'title':'Modèle','status':'Done'}); assert a.status_code==201
    client.post(f'/api/projects/{pid}/tasks',headers=headers,json={'title':'Rapport'})
    detail=client.get(f'/api/projects/{pid}').json(); assert detail['total_tasks']==2 and detail['completed_tasks']==1 and detail['progress']==50
    assert client.put(f'/api/projects/{pid}',headers=headers,json={'name':'Projet IA final','description':'','start_date':None,'deadline':None,'status':'In Progress'}).status_code==200
    assert client.delete(f'/api/projects/{pid}',headers=headers).status_code==200
