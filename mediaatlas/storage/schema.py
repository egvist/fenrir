from mediaatlas.storage.database import get_connection


def initialize_database() -> None:
    conn = get_connection()
    try:
        conn.execute("BEGIN")
        query = """
            CREATE TABLE IF NOT EXISTS library_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                external_id TEXT NOT NULL,
                media_type TEXT NOT NULL,
                status TEXT NOT NULL,
                rating INTEGER,
                notes TEXT,
                added_at TEXT NOT NULL,
                completed_at TEXT,
                title TEXT,
                cover_url TEXT,
                UNIQUE(source, external_id, media_type)
            );
        """
        conn.execute(query)
        columns = conn.execute("PRAGMA table_info(library_entries)").fetchall()
        column_names = {row[1] for row in columns}
        if "completed_at" not in column_names:
            conn.execute("ALTER TABLE library_entries ADD COLUMN completed_at TEXT;")

        if "title" not in column_names:
            conn.execute("ALTER TABLE library_entries ADD COLUMN title TEXT;")

        if "cover_url" not in column_names:
            conn.execute("ALTER TABLE library_entries ADD COLUMN cover_url TEXT;")
        column_types = {
            row[1]: row[2]
            for row in columns
        }

        if column_types["external_id"].upper() == "INTEGER":
            create_new_table_query = """
                CREATE TABLE library_entries_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL,
                    external_id TEXT NOT NULL,
                    media_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    rating INTEGER,
                    notes TEXT,
                    added_at TEXT NOT NULL,
                    completed_at TEXT,
                    title TEXT,
                    cover_url TEXT,
                    UNIQUE(source, external_id, media_type)
                );
            """

            conn.execute(create_new_table_query)
            copy_query = """
                INSERT INTO library_entries_new (
                    id,
                    source,
                    external_id,
                    media_type,
                    status,
                    rating,
                    notes,
                    added_at,
                    completed_at,
                    title,
                    cover_url
                )
                SELECT
                    id,
                    source,
                    CAST(external_id AS TEXT),
                    media_type,
                    status,
                    rating,
                    notes,
                    added_at,
                    completed_at,
                    title,
                    cover_url
                FROM library_entries;
            """
            conn.execute(copy_query)

            delete_query = """
                DROP TABLE library_entries;
            """
            conn.execute(delete_query)

            rename_query = """
                ALTER TABLE library_entries_new
                RENAME TO library_entries;
            """

            conn.execute(rename_query)

        play_order_query = """
            CREATE TABLE IF NOT EXISTS play_order (
                source TEXT NOT NULL,
                media_type TEXT NOT NULL,
                external_id TEXT NOT NULL,
                position INTEGER NOT NULL CHECK(position >= 0),
                PRIMARY KEY (source, media_type, external_id) 

            );
        """

        conn.execute(play_order_query)

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()