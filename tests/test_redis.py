"""Vérifie le cache et la messagerie Redis, avec ou sans serveur disponible."""
import json
import time
import uuid
from pathlib import Path

import pytest

from backend import redis_service


def test_unavailable_status_and_cache_fallback(monkeypatch):
    """L'application continue avec le calcul SQLite lorsque Redis manque."""
    monkeypatch.setattr(redis_service, 'client', lambda: None)
    assert redis_service.status()['available'] is False
    value, hit, _ = redis_service.cached('tfa:test:offline', lambda: {'count': 3})
    assert value == {'count': 3} and hit is False
    redis_service.publish_event('task.created', task_id=42)


class FauxRedis:
    """Client minimal simulant les opérations cache et publication."""
    def __init__(self):
        self.values = {}
        self.expirations = {}
        self.published = []

    def get(self, key):
        return self.values.get(key)

    def set(self, key, value, ex):
        self.values[key] = value
        self.expirations[key] = ex

    def delete(self, key):
        self.values.pop(key, None)

    def publish(self, channel, message):
        self.published.append((channel, json.loads(message)))
        return 0


def test_mock_cache_hit_ttl_invalidation_and_user_isolation(monkeypatch):
    """Le faux client vérifie l'isolation et l'invalidation côté service."""
    fake = FauxRedis()
    monkeypatch.setattr(redis_service, 'client', lambda: fake)
    user_a_key = 'tfa:dashboard:101'
    user_b_key = 'tfa:dashboard:202'

    first_a, hit_a, _ = redis_service.cached(user_a_key, lambda: {'user': 101})
    first_b, hit_b, _ = redis_service.cached(user_b_key, lambda: {'user': 202})
    second_a, second_hit, _ = redis_service.cached(user_a_key, lambda: {'user': 'incorrect'})

    assert first_a == {'user': 101} and not hit_a
    assert first_b == {'user': 202} and not hit_b
    assert second_a == {'user': 101} and second_hit
    assert fake.expirations[user_a_key] == redis_service.CACHE_TTL == 60
    redis_service.invalidate(101)
    assert user_a_key not in fake.values
    assert user_b_key in fake.values


def test_mock_application_event_publisher(monkeypatch):
    """Le publisher applicatif cible le canal réel et sérialise l'événement."""
    fake = FauxRedis()
    monkeypatch.setattr(redis_service, 'client', lambda: fake)
    redis_service.publish_task_event('task.status_changed', 77)
    assert fake.published == [('tfa:task-events', {'event': 'task.status_changed', 'task_id': 77})]


def test_real_redis_cache_expiration_and_pubsub_transport():
    """Vérifie cache, TTL et Pub/Sub sur le vrai serveur si celui-ci répond."""
    connection = redis_service.client()
    if connection is None:
        pytest.skip('redis-py indisponible')
    try:
        connection.ping()
    except Exception as error:
        pytest.skip(f'Serveur Redis non disponible : {error}')

    unique = uuid.uuid4().hex
    user_a = -int(unique[:12], 16)
    user_b = -int(unique[12:24], 16)
    key_a = f'tfa:dashboard:{user_a}'
    key_b = f'tfa:dashboard:{user_b}'
    expiry_key = f'tfa:test:{unique}:expiry'
    channel = 'tfa:task-events'
    pubsub = connection.pubsub()
    keys = [key_a, key_b, expiry_key]

    try:
        connection.delete(*keys)
        value_a, hit_a, _ = redis_service.cached(key_a, lambda: {'owner': 'A'})
        value_b, hit_b, _ = redis_service.cached(key_b, lambda: {'owner': 'B'})
        cached_a, cached_hit, _ = redis_service.cached(key_a, lambda: {'owner': 'incorrect'})
        assert value_a == {'owner': 'A'} and not hit_a
        assert value_b == {'owner': 'B'} and not hit_b
        assert cached_a == {'owner': 'A'} and cached_hit
        assert 0 < connection.ttl(key_a) <= redis_service.CACHE_TTL

        redis_service.invalidate(user_a)
        assert connection.get(key_a) is None
        assert connection.get(key_b) == json.dumps({'owner': 'B'})

        connection.set(expiry_key, 'temporary', ex=1)
        assert 0 < connection.ttl(expiry_key) <= 1
        time.sleep(1.1)
        assert connection.get(expiry_key) is None

        pubsub.subscribe(channel)
        confirmation = pubsub.get_message(timeout=1)
        assert confirmation and confirmation['type'] == 'subscribe'
        task_id = -int(unique[24:36], 16)
        redis_service.publish_task_event('test.redis_integration', task_id)
        received = pubsub.get_message(timeout=2)
        assert received and received['type'] == 'message'
        assert json.loads(received['data']) == {'event': 'test.redis_integration', 'task_id': task_id}
    finally:
        pubsub.close()
        connection.delete(*keys)


def test_demo_routes_removed_openapi_preserved_and_frontend_clean(client):
    """Swagger conserve les routes métier et ne publie plus celles du laboratoire."""
    docs = client.get('/docs')
    redoc = client.get('/redoc')
    schema_response = client.get('/openapi.json')
    assert docs.status_code == 200
    assert redoc.status_code == 200
    assert schema_response.status_code == 200
    schema = schema_response.json()
    paths = schema['paths']
    assert '/api/redis/status' in paths
    for removed_path in (
        '/api/redis/cache-demo',
        '/api/redis/structures-demo',
        '/api/redis/pubsub-demo',
    ):
        assert removed_path not in paths
    for retained_path in (
        '/api/auth/login',
        '/api/tasks',
        '/api/projects',
        '/api/notifications',
        '/api/dashboard/stats',
        '/api/health',
    ):
        assert retained_path in paths

    root = Path(__file__).resolve().parents[1]
    html = (root / 'frontend/index.html').read_text(encoding='utf-8')
    dashboard = (root / 'frontend/js/dashboard.js').read_text(encoding='utf-8')
    styles = (root / 'frontend/css/style.css').read_text(encoding='utf-8')
    assert 'Redis Lab' not in html + dashboard + styles
    assert '/js/redis-lab.js' not in html
    assert 'href="/docs"' not in html
    assert 'data-page="dashboard"' in html
    assert 'data-page="tasks"' in html
    assert 'data-page="projects"' in html
    assert 'data-page="join"' in html
    assert 'cache-note' not in dashboard + styles
