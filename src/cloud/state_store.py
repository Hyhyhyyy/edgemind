"""Transactional incident history across local service restarts."""
import json
import sqlite3
from pathlib import Path


class StateStore:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as connection:
            connection.execute('CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY, payload TEXT NOT NULL)')

    def load(self):
        with sqlite3.connect(self.path) as connection:
            row = connection.execute('SELECT payload FROM state WHERE id=1').fetchone()
        return json.loads(row[0]) if row else {'incidents': [], 'actions': []}

    def save(self, payload):
        with sqlite3.connect(self.path) as connection:
            connection.execute('INSERT OR REPLACE INTO state VALUES (1, ?)',
                               (json.dumps(payload, ensure_ascii=False),))
