"""Fixtures de tests isolées dans le projet, sans toucher à la base de développement."""
import shutil
import uuid
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

TEST_DATA=Path(__file__).resolve().parent/'.test-data'

@pytest.fixture
def isolated_dir():
    """Crée puis nettoie un dossier temporaire sous TeamFlow-Academic/tests."""
    path=TEST_DATA/uuid.uuid4().hex
    path.mkdir(parents=True,exist_ok=False)
    try:
        yield path
    finally:
        shutil.rmtree(path,ignore_errors=True)

@pytest.fixture
def client(isolated_dir, monkeypatch):
    """Lance FastAPI avec une base séparée située dans le dossier temporaire du projet."""
    monkeypatch.setenv('DATABASE_PATH',str(isolated_dir/'test.db'))
    from backend.main import app
    with TestClient(app) as test_client:
        yield test_client
