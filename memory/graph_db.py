import sqlite3
import time
from pathlib import Path
from typing import List, Dict, Any, Tuple

class GraphDB:
    def __init__(self):
        self.base_dir = Path(__file__).resolve().parent.parent
        self.db_path = self.base_dir / "memory" / "knowledge_graph.db"
        self._init_db()

    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        # Triplets table: (Subject, Predicate, Object)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS triplets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject TEXT,
                predicate TEXT,
                object TEXT,
                importance INTEGER,
                created_at REAL,
                last_updated REAL,
                UNIQUE(subject, predicate, object)
            )
        """)
        # Indexes for fast relationship traversal
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_subject ON triplets(subject)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_object ON triplets(object)")
        conn.commit()
        conn.close()

    def add_triplet(self, subject: str, predicate: str, obj: str, importance: int = 5):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        now = time.time()
        try:
            cursor.execute("""
                INSERT INTO triplets (subject, predicate, object, importance, created_at, last_updated)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(subject, predicate, object) DO UPDATE SET
                    importance = max(importance, excluded.importance),
                    last_updated = excluded.last_updated
            """, (subject.strip().lower(), predicate.strip().lower(), obj.strip().lower(), importance, now, now))
            conn.commit()
        except Exception as e:
            print(f"[GraphDB] ⚠️ Error adding triplet: {e}")
        finally:
            conn.close()

    def query_relationships(self, entity: str, limit: int = 10) -> List[Tuple[str, str, str]]:
        """Find all relationships connected to an entity (1-hop)"""
        entity = entity.strip().lower()
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT subject, predicate, object FROM triplets 
            WHERE subject = ? OR object = ?
            ORDER BY importance DESC, last_updated DESC
            LIMIT ?
        """, (entity, entity, limit))
        results = cursor.fetchall()
        conn.close()
        return results

    def get_all_entities(self) -> List[str]:
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT DISTINCT subject FROM triplets UNION SELECT DISTINCT object FROM triplets")
        entities = [row[0] for row in cursor.fetchall()]
        conn.close()
        return entities

graph_db = GraphDB()
