"""Une migration additive conserve les tables et les données déjà présentes."""
import sqlite3
from backend.database import initialize_database, connect


def test_legacy_records_survive_collaboration_migration(isolated_dir):
    path=str(isolated_dir/'legacy.db')
    connection=sqlite3.connect(path)
    connection.executescript('''
      PRAGMA foreign_keys=ON;
      CREATE TABLE users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,full_name TEXT,password_hash TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE projects(id INTEGER PRIMARY KEY,owner_id INTEGER REFERENCES users(id),name TEXT,description TEXT DEFAULT '',start_date TEXT,deadline TEXT,status TEXT DEFAULT 'In Progress',created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE tasks(id INTEGER PRIMARY KEY,owner_id INTEGER REFERENCES users(id),project_id INTEGER REFERENCES projects(id),title TEXT,description TEXT DEFAULT '',category TEXT DEFAULT 'Course',priority TEXT DEFAULT 'Medium',status TEXT DEFAULT 'To Do',deadline TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      INSERT INTO users(id,email,full_name,password_hash) VALUES(1,'legacy@example.edu','Ancienne étudiante','hash-preserve');
      INSERT INTO projects(id,owner_id,name) VALUES(7,1,'Projet existant');
      INSERT INTO tasks(id,owner_id,project_id,title) VALUES(12,1,7,'Tâche existante');
    ''')
    connection.close()
    initialize_database(path)
    with connect(path) as migrated:
        assert migrated.execute('SELECT full_name FROM users WHERE id=1').fetchone()[0]=='Ancienne étudiante'
        assert migrated.execute('SELECT title FROM tasks WHERE id=12').fetchone()[0]=='Tâche existante'
        assert migrated.execute('SELECT role FROM project_members WHERE project_id=7 AND user_id=1').fetchone()[0]=='Owner'
        assert migrated.execute("SELECT COUNT(*) FROM project_tasks").fetchone()[0]==0
