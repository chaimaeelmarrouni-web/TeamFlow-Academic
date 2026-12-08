"""Ouverture de SQLite et création du schéma pédagogique de l'application."""
import os
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def database_path() -> str:
    """Retourne le chemin SQLite configuré, relatif à la racine du projet si besoin."""
    configured = os.getenv("DATABASE_PATH", "data/teamflow_academic.db")
    path = Path(configured)
    return str(path if path.is_absolute() else ROOT / path)


def connect(path: str | None = None) -> sqlite3.Connection:
    """Ouvre SQLite avec des lignes nommées et les clés étrangères activées."""
    target = path or database_path()
    Path(target).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(target, isolation_level=None)
    connection.row_factory = sqlite3.Row
    # SQLite désactive les clés étrangères par défaut : cette option protège les relations.
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database(path: str | None = None) -> None:
    """Crée les tables si elles n'existent pas, sans ajouter de fausses données."""
    with connect(path) as db:
        # Les sessions opaques sont côté serveur; le navigateur ne reçoit qu'un identifiant aléatoire.
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL UNIQUE COLLATE NOCASE,
            full_name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            csrf_token TEXT NOT NULL,
            expires_at INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            start_date TEXT,
            deadline TEXT,
            status TEXT NOT NULL DEFAULT 'In Progress' CHECK(status IN ('To Do','In Progress','Done')),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL DEFAULT 'Course' CHECK(category IN ('Course','Homework','Exam','Internship','Personal','Project')),
            priority TEXT NOT NULL DEFAULT 'Medium' CHECK(priority IN ('Low','Medium','High')),
            status TEXT NOT NULL DEFAULT 'To Do' CHECK(status IN ('To Do','In Progress','Done')),
            deadline TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS tasks_owner_deadline ON tasks(owner_id, deadline);
        """)
        # Les nouvelles colonnes sont ajoutées sans supprimer ni recréer les tables existantes.
        project_columns = {row['name'] for row in db.execute('PRAGMA table_info(projects)')}
        if 'updated_at' not in project_columns:
            db.execute('ALTER TABLE projects ADD COLUMN updated_at TEXT')
        db.execute('UPDATE projects SET updated_at=created_at WHERE updated_at IS NULL')
        db.executescript("""
        CREATE TABLE IF NOT EXISTS project_members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            role TEXT NOT NULL CHECK(role IN ('Owner','Member')),
            joined_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(project_id, user_id)
        );
        CREATE INDEX IF NOT EXISTS project_members_user ON project_members(user_id, project_id);
        CREATE TABLE IF NOT EXISTS project_invitations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            code_hash TEXT NOT NULL UNIQUE,
            created_by INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            revoked_at TEXT,
            expires_at TEXT
        );
        CREATE UNIQUE INDEX IF NOT EXISTS one_active_invitation_per_project
            ON project_invitations(project_id) WHERE revoked_at IS NULL;
        CREATE TABLE IF NOT EXISTS project_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            creator_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            assigned_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            priority TEXT NOT NULL DEFAULT 'Medium' CHECK(priority IN ('Low','Medium','High','Urgent')),
            status TEXT NOT NULL DEFAULT 'To Do' CHECK(status IN ('To Do','In Progress','Review','Done')),
            deadline TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS project_tasks_board ON project_tasks(project_id, status, deadline);
        CREATE INDEX IF NOT EXISTS project_tasks_assignee ON project_tasks(assigned_user_id, status);
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            recipient_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL,
            task_id INTEGER REFERENCES project_tasks(id) ON DELETE SET NULL,
            type TEXT NOT NULL,
            message TEXT NOT NULL,
            is_read INTEGER NOT NULL DEFAULT 0 CHECK(is_read IN (0,1)),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS notifications_recipient_unread ON notifications(recipient_user_id, is_read, created_at DESC);
        CREATE TABLE IF NOT EXISTS project_activities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            actor_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
            action_type TEXT NOT NULL,
            task_id INTEGER REFERENCES project_tasks(id) ON DELETE SET NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS project_activities_recent ON project_activities(project_id, created_at DESC);
        """)
        # Les propriétaires des projets déjà présents deviennent membres Owner, sans toucher aux projets.
        db.execute("""INSERT OR IGNORE INTO project_members(project_id,user_id,role)
                      SELECT id,owner_id,'Owner' FROM projects""")
