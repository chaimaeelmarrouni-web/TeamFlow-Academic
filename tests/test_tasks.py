"""Tests des tâches, filtres, validation et séparation des comptes."""
from tests.test_auth import register

def login(client,email):
    client.post('/api/auth/login',json={'email':email,'password':'MotDePasseSecurise123'})
    return {'X-CSRF-Token':client.cookies.get('tfa_csrf')}
def test_task_crud_filters_and_owner_isolation(client):
    register(client,'one@example.edu'); register(client,'two@example.edu')
    headers=login(client,'one@example.edu')
    created=client.post('/api/tasks',headers=headers,json={'title':'Réviser Python','category':'Course','priority':'High'}); assert created.status_code==201
    task_id=created.json()['id']
    assert client.get('/api/tasks?q=Python&priority=High').json()[0]['id']==task_id
    assert client.put(f'/api/tasks/{task_id}',headers=headers,json={'title':'Python terminé','status':'Done'}).status_code==200
    login(client,'two@example.edu')
    assert client.get(f'/api/tasks/{task_id}').status_code==404
    assert client.get('/api/tasks').json()==[]
    headers=login(client,'one@example.edu')
    assert client.delete(f'/api/tasks/{task_id}',headers=headers).status_code==200
    assert client.get('/api/tasks').json()==[]
def test_task_validation(client):
    register(client); headers=login(client,'a@example.edu')
    assert client.post('/api/tasks',headers=headers,json={'title':'','priority':'Urgent'}).status_code==422
