from pathlib import Path
from contextlib import contextmanager
import os
import sqlite3

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / '.turisty' / 'storage.sqlite3'
DEFAULT_SCHEMA_PATH = BASE_DIR / 'schema.sql'


@contextmanager
def get_db(path=None):
    selected = str(path or os.environ.get('TURISTY_DB') or DEFAULT_DB_PATH)
    if selected != ':memory:':
        Path(selected).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(selected, timeout=15)
    conn.execute('PRAGMA foreign_keys = ON')
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_schema():
    with get_db() as conn:
        conn.executescript(DEFAULT_SCHEMA_PATH.read_text(encoding='utf-8'))
        # Migration additive pour les bases des soumissions précédentes.
        conn.execute('BEGIN IMMEDIATE')
        fields = {row['name'] for row in conn.execute('PRAGMA table_info(program)')}
        additions = {'NbPersonnes': 'INTEGER NOT NULL DEFAULT 1',
                     'CoutTotal': 'NUMERIC NOT NULL DEFAULT 0',
                     'Interet': 'TEXT', 'TrancheAge': 'TEXT', 'Categorie': 'TEXT'}
        for name, definition in additions.items():
            if name not in fields:
                conn.execute(f'ALTER TABLE program ADD COLUMN {name} {definition}')
        conn.executescript('''
            CREATE TABLE IF NOT EXISTS EtapeDetails (
                IdEtape INTEGER PRIMARY KEY REFERENCES Etape(IdEtape) ON DELETE CASCADE,
                NumeroJour INTEGER NOT NULL, NomLieu TEXT NOT NULL,
                Cout NUMERIC NOT NULL CHECK(Cout >= 0)
            );
            CREATE TABLE IF NOT EXISTS SessionCompte (
                JetonHash TEXT PRIMARY KEY,
                IdCompte INTEGER NOT NULL REFERENCES Compte(IdCompte) ON DELETE CASCADE,
                Csrf TEXT NOT NULL, Expiration TEXT NOT NULL
            );
        ''')
