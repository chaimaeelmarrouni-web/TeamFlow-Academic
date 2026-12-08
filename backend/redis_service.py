"""Accès Redis facultatif : SQLite reste la source de vérité."""
import json
import os
import time
from typing import Any

try:
    import redis
except ImportError:  # Permet le démarrage même si redis-py n'est pas installé.
    redis = None

CACHE_TTL = 60


def client():
    """Construit un client Redis à partir de REDIS_URL; None signifie indisponible."""
    if redis is None:
        return None
    return redis.Redis.from_url(os.getenv('REDIS_URL', 'redis://127.0.0.1:6380/0'), decode_responses=True, socket_connect_timeout=0.4, socket_timeout=0.4)


def status() -> dict[str, Any]:
    """Teste réellement Redis et retourne son état pour le diagnostic technique."""
    try:
        connection = client()
        if connection is None:
            return {'available': False, 'message': 'redis-py indisponible'}
        connection.ping()
        return {'available': True, 'message': 'Redis connecté'}
    except Exception:
        return {'available': False, 'message': 'Redis unavailable'}


def cached(key: str, loader):
    """Retourne (valeur, hit, millisecondes); calcule avec SQLite si le cache est absent."""
    start = time.perf_counter()
    connection = client()
    if connection is not None:
        try:
            value = connection.get(key)
            if value is not None:
                return json.loads(value), True, round((time.perf_counter()-start)*1000, 2)
        except Exception:
            pass
    result = loader()
    if connection is not None:
        try:
            # SET EX enregistre le JSON avec une expiration automatique de 60 secondes.
            connection.set(key, json.dumps(result), ex=CACHE_TTL)
        except Exception:
            pass
    return result, False, round((time.perf_counter()-start)*1000, 2)


def invalidate(user_id: int) -> None:
    """Supprime les statistiques de cet étudiant après un changement de données."""
    try:
        connection = client()
        if connection:
            connection.delete(f'tfa:dashboard:{user_id}')
    except Exception:
        pass


def publish_event(event: str, project_id: int | None = None, task_id: int | None = None) -> None:
    """Diffuse un événement facultatif sans remplacer sa persistance dans SQLite."""
    try:
        connection = client()
        if connection:
            # PUBLISH ne contacte que les abonnés actuellement actifs sur ce canal.
            payload={'event':event}
            if project_id is not None: payload['project_id']=project_id
            if task_id is not None: payload['task_id']=task_id
            connection.publish('tfa:task-events',json.dumps(payload))
    except Exception:
        pass


def publish_task_event(event: str, task_id: int) -> None:
    """Publie un événement de tâche sur le canal Redis si le service répond."""
    publish_event(event,task_id=task_id)


