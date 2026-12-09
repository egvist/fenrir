from mediaatlas.storage.database import get_connection


def initialize_database() -> None:
    conn = get_connection()
    try:
        query = """
            CREATE TABLE IF NOT EXISTS library_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                external_id INTEGER NOT NULL,
                media_type TEXT NOT NULL,
                status TEXT NOT NULL,
                rating INTEGER,
                notes TEXT,
                added_at TEXT NOT NULL,
                completed_at TEXT,
                UNIQUE(source, external_id, media_type)
            );
        """
        conn.execute(query)
        columns = conn.execute("PRAGMA table_info(library_entries)").fetchall()
        column_names = {row[1] for row in columns}
        if "completed_at" not in column_names:
            conn.execute("ALTER TABLE library_entries ADD COLUMN completed_at TEXT;")
        conn.commit()
    finally:
        conn.close()