"""Application FastAPI et routes REST de TeamFlow-Academic."""
import hashlib, os, secrets, sqlite3, time
from contextlib import closing, asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request, Response, Depends
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from .database import connect, initialize_database
from .models import RegisterInput, LoginInput, TaskInput, ProjectInput
from .auth import current_user, require_csrf
from . import redis_service
from .routes.collaboration import router as collaboration_router

ROOT = Path(__file__).resolve().parent.parent
COOKIE_SECURE = os.getenv('COOKIE_SECURE', 'false').lower() == 'true'
hasher = PasswordHasher()
@asynccontextmanager
async def lifespan(application):
    """Initialise SQLite une fois au démarrage de l'application ASGI."""
    initialize_database()
    yield

app = FastAPI(title='TeamFlow-Academic API', description='Gestion académique personnelle avec SQLite et Redis facultatif', version='1.0', lifespan=lifespan)
# Origine explicite : l'interface est servie par la même application.
app.add_middleware(CORSMiddleware, allow_origins=['http://127.0.0.1:3010','http://localhost:3010'], allow_credentials=True, allow_methods=['GET','POST','PUT','PATCH','DELETE'], allow_headers=['Content-Type','X-CSRF-Token'])
app.include_router(collaboration_router)


def db():
    """Ouvre une connexion courte; les appels SQL utilisent toujours des paramètres."""
    return connect()


@app.post('/api/auth/register', status_code=201)
def register(data: RegisterInput):
    """Valide, hache avec Argon2id et enregistre un compte sans conserver le mot de passe."""
    with closing(db()) as conn:
        try:
            conn.execute('INSERT INTO users(email,full_name,password_hash) VALUES(?,?,?)', (data.email.lower(), data.full_name.strip(), hasher.hash(data.password)))
            user_id = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
        except sqlite3.IntegrityError:
            raise HTTPException(409, 'Cette adresse email est déjà utilisée')
    return {'id': user_id, 'email': data.email.lower(), 'full_name': data.full_name.strip()}

@app.post('/api/auth/login')
def login(data: LoginInput, response: Response):
    """Vérifie Argon2 et crée un cookie de session opaque et une protection CSRF."""
    with closing(db()) as conn:
        row = conn.execute('SELECT id,email,full_name,password_hash FROM users WHERE email=?', (data.email.lower(),)).fetchone()
        if not row:
            raise HTTPException(401, 'Email ou mot de passe incorrect')
        try:
            hasher.verify(row['password_hash'], data.password)
        except VerifyMismatchError:
            raise HTTPException(401, 'Email ou mot de passe incorrect')
        raw, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        conn.execute('INSERT INTO sessions(token_hash,user_id,csrf_token,expires_at) VALUES(?,?,?,?)', (hashlib.sha256(raw.encode()).hexdigest(), row['id'], csrf, int(time.time())+60*60*24*7))
    response.set_cookie('tfa_session', raw, httponly=True, secure=COOKIE_SECURE, samesite='strict', max_age=604800, path='/')
    response.set_cookie('tfa_csrf', csrf, httponly=False, secure=COOKIE_SECURE, samesite='strict', max_age=604800, path='/')
    return {'id':row['id'],'email':row['email'],'full_name':row['full_name']}

@app.get('/api/auth/me')
def me(user=Depends(current_user)):
    """Retourne le profil associé à la session actuellement validée."""
    with closing(db()) as conn:
        row=conn.execute('SELECT id,email,full_name FROM users WHERE id=?',(user['id'],)).fetchone()
    return dict(row)

@app.post('/api/auth/logout')
def logout(response: Response, request: Request, user=Depends(require_csrf)):
    """Révoque la session serveur puis efface ses cookies dans le navigateur."""
    raw=request.cookies.get('tfa_session')
    with closing(db()) as conn:
        conn.execute('DELETE FROM sessions WHERE token_hash=?',(hashlib.sha256(raw.encode()).hexdigest(),))
    response.delete_cookie('tfa_session',path='/'); response.delete_cookie('tfa_csrf',path='/')
    return {'message':'Déconnexion effectuée'}

@app.get('/api/tasks')
def list_tasks(request: Request, user=Depends(current_user)):
    """Liste les tâches du propriétaire uniquement, avec recherche, filtres et tri."""
    clauses=['t.owner_id=?']; values=[user['id']]
    for param,col in [('q','title'),('category','category'),('priority','priority'),('status','status')]:
        value=request.query_params.get(param)
        if value:
            clauses.append(f"t.{col} LIKE ?" if param=='q' else f't.{col}=?'); values.append(f'%{value}%' if param=='q' else value)
    with closing(db()) as conn:
        rows=conn.execute('SELECT t.*,p.name AS project_name FROM tasks t LEFT JOIN projects p ON p.id=t.project_id WHERE '+' AND '.join(clauses)+' ORDER BY CASE WHEN t.deadline IS NULL THEN 1 ELSE 0 END, t.deadline',values).fetchall()
    return [dict(row) for row in rows]

@app.post('/api/tasks',status_code=201)
def create_task(data:TaskInput,user=Depends(require_csrf)):
    """Insère une tâche après vérification que le projet éventuel appartient au compte."""
    values=data.model_dump(); values['deadline']=str(values['deadline']) if values['deadline'] else None
    with closing(db()) as conn:
        if values['project_id'] is not None and not conn.execute('SELECT 1 FROM projects WHERE id=? AND owner_id=?',(values['project_id'],user['id'])).fetchone(): raise HTTPException(404,'Projet introuvable')
        cur=conn.execute('INSERT INTO tasks(owner_id,project_id,title,description,category,priority,status,deadline) VALUES(?,?,?,?,?,?,?,?)',(user['id'],values['project_id'],values['title'],values['description'],values['category'],values['priority'],values['status'],values['deadline']))
        result=conn.execute('SELECT * FROM tasks WHERE id=?',(cur.lastrowid,)).fetchone()
    redis_service.invalidate(user['id']); redis_service.publish_task_event('created', result['id']); return dict(result)

@app.get('/api/tasks/{task_id}')
def get_task(task_id:int,user=Depends(current_user)):
    """Lit une tâche en combinant son identifiant et le propriétaire dans le SQL."""
    with closing(db()) as conn: row=conn.execute('SELECT * FROM tasks WHERE id=? AND owner_id=?',(task_id,user['id'])).fetchone()
    if not row: raise HTTPException(404,'Tâche introuvable')
    return dict(row)

@app.put('/api/tasks/{task_id}')
def update_task(task_id:int,data:TaskInput,user=Depends(require_csrf)):
    """Modifie une tâche appartenant à l'utilisateur et invalide les statistiques en cache."""
    v=data.model_dump(); v['deadline']=str(v['deadline']) if v['deadline'] else None
    with closing(db()) as conn:
        if v['project_id'] is not None and not conn.execute('SELECT 1 FROM projects WHERE id=? AND owner_id=?',(v['project_id'],user['id'])).fetchone(): raise HTTPException(404,'Projet introuvable')
        cur=conn.execute('UPDATE tasks SET project_id=?,title=?,description=?,category=?,priority=?,status=?,deadline=? WHERE id=? AND owner_id=?',(v['project_id'],v['title'],v['description'],v['category'],v['priority'],v['status'],v['deadline'],task_id,user['id']))
        row=conn.execute('SELECT * FROM tasks WHERE id=? AND owner_id=?',(task_id,user['id'])).fetchone()
    if not row: raise HTTPException(404,'Tâche introuvable')
    redis_service.invalidate(user['id']); redis_service.publish_task_event('updated', task_id); return dict(row)

@app.delete('/api/tasks/{task_id}')
def delete_task(task_id:int,user=Depends(require_csrf)):
    """Supprime uniquement la tâche possédée, puis invalide le cache du tableau de bord."""
    with closing(db()) as conn: cur=conn.execute('DELETE FROM tasks WHERE id=? AND owner_id=?',(task_id,user['id']))
    if not cur.rowcount: raise HTTPException(404,'Tâche introuvable')
    redis_service.invalidate(user['id']); redis_service.publish_task_event('deleted', task_id); return {'deleted':True}

@app.post('/api/projects',status_code=201)
def create_project(data:ProjectInput,user=Depends(require_csrf)):
    """Crée un projet pour le propriétaire déterminé par la session vérifiée."""
    v=data.model_dump(); v['start_date']=str(v['start_date']) if v['start_date'] else None; v['deadline']=str(v['deadline']) if v['deadline'] else None
    with closing(db()) as conn:
        conn.execute('BEGIN IMMEDIATE')
        try:
            cur=conn.execute('INSERT INTO projects(owner_id,name,description,start_date,deadline,status,updated_at) VALUES(?,?,?,?,?,?,CURRENT_TIMESTAMP)',(user['id'],v['name'],v['description'],v['start_date'],v['deadline'],v['status']))
            project_id=cur.lastrowid
            conn.execute("INSERT INTO project_members(project_id,user_id,role) VALUES(?,?,'Owner')",(project_id,user['id']))
            conn.execute("INSERT INTO project_activities(project_id,actor_user_id,action_type,message) VALUES(?,?,'project.created',?)",(project_id,user['id'],f"{v['name']} a été créé."))
            invitation_code=secrets.token_urlsafe(24)
            invitation_hash=hashlib.sha256(invitation_code.encode()).hexdigest()
            conn.execute("INSERT INTO project_invitations(project_id,code_hash,created_by,expires_at) VALUES(?,?,?,datetime('now','+30 days'))",(project_id,invitation_hash,user['id']))
            conn.execute("INSERT INTO project_activities(project_id,actor_user_id,action_type,message) VALUES(?,?,'invitation.created','Un code initial a été créé avec le projet.')",(project_id,user['id']))
            row=conn.execute('SELECT * FROM projects WHERE id=?',(project_id,)).fetchone()
            conn.commit()
        except Exception:
            conn.rollback(); raise
    redis_service.invalidate(user['id']); return {**dict(row),'invitation_code':invitation_code,'invitation_expires_in_days':30}

@app.get('/api/dashboard/stats')
def dashboard(user=Depends(current_user)):
    """Calcule les statistiques SQL; Redis les conserve au plus 60 secondes."""
    def load():
        with closing(db()) as conn:
            counts=conn.execute("SELECT COUNT(*) total,SUM(status='Done') completed,SUM(status!='Done') pending,SUM(status!='Done' AND deadline < date('now')) overdue FROM tasks WHERE owner_id=?",(user['id'],)).fetchone()
            projects=conn.execute("""SELECT COUNT(*) total,AVG(CASE WHEN total_tasks=0 THEN 0 ELSE done_tasks*100.0/total_tasks END) rate FROM (SELECT p.id,COUNT(t.id) total_tasks,SUM(t.status='Done') done_tasks FROM projects p JOIN project_members m ON m.project_id=p.id LEFT JOIN project_tasks t ON t.project_id=p.id WHERE m.user_id=? GROUP BY p.id)""",(user['id'],)).fetchone()
            shared=conn.execute("""SELECT COUNT(*) total,SUM(status='Done') completed FROM project_tasks WHERE assigned_user_id=?""",(user['id'],)).fetchone()
            group_projects=conn.execute("""SELECT p.id,p.name,p.deadline,m.role FROM projects p JOIN project_members m ON m.project_id=p.id WHERE m.user_id=? ORDER BY p.updated_at DESC LIMIT 5""",(user['id'],)).fetchall()
            assigned_upcoming=conn.execute("""SELECT t.id,t.title,t.status,t.priority,t.deadline,p.name project_name FROM project_tasks t JOIN projects p ON p.id=t.project_id WHERE t.assigned_user_id=? AND t.status!='Done' ORDER BY t.deadline IS NULL,t.deadline LIMIT 5""",(user['id'],)).fetchall()
            upcoming=conn.execute("SELECT id,title,category,priority,status,deadline FROM tasks WHERE owner_id=? AND status!='Done' ORDER BY deadline LIMIT 6",(user['id'],)).fetchall()
            recent=conn.execute("SELECT id,title,status,created_at FROM tasks WHERE owner_id=? ORDER BY created_at DESC,id DESC LIMIT 5",(user['id'],)).fetchall()
            by_status=conn.execute('SELECT status,COUNT(*) count FROM tasks WHERE owner_id=? GROUP BY status',(user['id'],)).fetchall()
            by_category=conn.execute('SELECT category,COUNT(*) count FROM tasks WHERE owner_id=? GROUP BY category',(user['id'],)).fetchall()
        return {'total_tasks':counts['total'],'completed_tasks':counts['completed'] or 0,'pending_tasks':counts['pending'] or 0,'overdue_tasks':counts['overdue'] or 0,'total_projects':projects['total'],'project_completion_rate':round(projects['rate'] or 0,1),'group_projects':[dict(r) for r in group_projects],'assigned_shared_tasks':shared['total'],'completed_shared_tasks':shared['completed'] or 0,'assigned_upcoming':[dict(r) for r in assigned_upcoming],'upcoming':[dict(r) for r in upcoming],'recent_activities':[dict(r) for r in recent],'by_status':[dict(r) for r in by_status],'by_category':[dict(r) for r in by_category]}
    stats,hit,millis=redis_service.cached(f"tfa:dashboard:{user['id']}",load)
    return {**stats,'cache':{'result':'HIT' if hit else 'MISS','response_ms':millis,'ttl_seconds':redis_service.CACHE_TTL if redis_service.status()['available'] else None}}

@app.get('/api/health')
def health():
    """Confirme que FastAPI répond sans rendre Redis obligatoire au démarrage."""
    return {'status':'ok','redis_available':redis_service.status()['available']}


@app.get('/api/redis/status')
def redis_status(user=Depends(current_user)):
    """Expose l'état réel de Redis pour le diagnostic technique."""
    return redis_service.status()

@app.get('/')
def home():
    """Sert la page d'accueil HTML de l'application."""
    return FileResponse(ROOT/'frontend'/'index.html')

# Le montage statique vient après toutes les routes API pour ne pas les masquer.
app.mount('/',StaticFiles(directory=ROOT/'frontend',html=True),name='frontend')
