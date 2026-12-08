"""Vérification commune des sessions et de la protection CSRF."""
import hashlib
import secrets
import time
from fastapi import Depends, HTTPException, Request
from .database import connect


def current_user(request: Request) -> dict:
    """Vérifie le cookie opaque dans SQLite et renvoie l'identité serveur."""
    raw=request.cookies.get('tfa_session')
    if not raw:
        raise HTTPException(401,'Connexion requise')
    token_hash=hashlib.sha256(raw.encode()).hexdigest()
    with connect() as conn:
        row=conn.execute('SELECT user_id,csrf_token,expires_at FROM sessions WHERE token_hash=?',(token_hash,)).fetchone()
        if not row or row['expires_at']<int(time.time()):
            conn.execute('DELETE FROM sessions WHERE token_hash=?',(token_hash,))
            raise HTTPException(401,'Session invalide ou expirée')
        return {'id':row['user_id'],'csrf':row['csrf_token']}


def require_csrf(request: Request, user=Depends(current_user)):
    """Exige un jeton CSRF lié à la session pour chaque mutation authentifiée."""
    supplied=request.headers.get('X-CSRF-Token')
    cookie=request.cookies.get('tfa_csrf')
    if not supplied or not cookie or not secrets.compare_digest(supplied,cookie) or not secrets.compare_digest(supplied,user['csrf']):
        raise HTTPException(403,'Jeton CSRF invalide')
    return user
