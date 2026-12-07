from mediaatlas.storage.database import get_connection


def initialize_database() -> None:
    conn = get_connection()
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
            UNIQUE(source, external_id, media_type)
        );
    """

    conn.execute(query)
    conn.commit()
    conn.close()