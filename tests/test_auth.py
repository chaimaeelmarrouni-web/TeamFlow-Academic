"""Tests du cycle de vie du compte et de la session."""
def register(client,email='a@example.edu'):
    return client.post('/api/auth/register',json={'full_name':'Étudiante Test','email':email,'password':'MotDePasseSecurise123'})
def csrf(client):
    return {'X-CSRF-Token':client.cookies.get('tfa_csrf') or ''}
def test_register_duplicate_and_login_errors(client):
    assert register(client).status_code==201
    assert register(client).status_code==409
    assert client.post('/api/auth/login',json={'email':'a@example.edu','password':'incorrect'}).status_code==401
    assert client.post('/api/auth/login',json={'email':'missing@example.edu','password':'incorrect'}).status_code==401
def test_login_private_logout_and_expired_session(client):
    register(client)
    assert client.get('/api/tasks').status_code==401
    assert client.post('/api/auth/login',json={'email':'a@example.edu','password':'MotDePasseSecurise123'}).status_code==200
    assert client.get('/api/auth/me').status_code==200
    assert client.post('/api/auth/logout',headers=csrf(client)).status_code==200
    assert client.get('/api/tasks').status_code==401
    # Restaure une session, puis place sa date d'expiration dans le passé en base isolée.
    client.post('/api/auth/login',json={'email':'a@example.edu','password':'MotDePasseSecurise123'})
    import hashlib
    from backend.database import connect
    token=client.cookies.get('tfa_session')
    with connect() as db:
        db.execute('UPDATE sessions SET expires_at=0 WHERE token_hash=?',(hashlib.sha256(token.encode()).hexdigest(),))
    assert client.get('/api/auth/me').status_code==401
    client.cookies.set('tfa_session','invalid-session')
    assert client.get('/api/auth/me').status_code==401
def test_csrf_is_required_for_changes(client):
    register(client); client.post('/api/auth/login',json={'email':'a@example.edu','password':'MotDePasseSecurise123'})
    response=client.post('/api/tasks',json={'title':'Étudier'})
    assert response.status_code==403


def test_frontend_cors_allows_cookie_and_patch_requests(client):
    """Le frontend séparé peut envoyer PATCH avec les cookies et l'en-tête CSRF."""
    response=client.options('/api/notifications/read-all',headers={
        'Origin':'http://127.0.0.1:3010',
        'Access-Control-Request-Method':'PATCH',
        'Access-Control-Request-Headers':'content-type,x-csrf-token'
    })
    assert response.status_code==200
    assert response.headers['access-control-allow-origin']=='http://127.0.0.1:3010'
    assert 'PATCH' in response.headers['access-control-allow-methods']


def test_frontend_shell_and_health_route(client):
    """La page servie par FastAPI et son endpoint de santé restent disponibles."""
    assert client.get('/').status_code==200
    assert 'TeamFlow' in client.get('/').text
    assert client.get('/docs').status_code==200
    response=client.get('/api/health')
    assert response.status_code==200 and response.json()['status']=='ok'
